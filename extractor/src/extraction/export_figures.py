"""Index figure occurrences with captions, image regions and page fallbacks."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
TOC = re.compile(_piping_reference_rc3('rc3:extraction.export_figures:11:17'), re.M)
SUPPLEMENT = {'A-3.5-1': _piping_reference('extraction.export_figures:11:15'), 'D-1-1': _piping_reference('extraction.export_figures:11:29'), 'E-2-1': _piping_reference('extraction.export_figures:11:43'), 'F-1-1': _piping_reference('extraction.export_figures:12:13'), 'F-1-2': _piping_reference('extraction.export_figures:12:27'), 'F-1-3': _piping_reference('extraction.export_figures:12:41'), 'F-1-4': _piping_reference('extraction.export_figures:13:13'), 'F-2.1-1': _piping_reference('extraction.export_figures:13:29'), 'F-2.1.5-1': _piping_reference('extraction.export_figures:13:47'), 'F-2.2-1': _piping_reference('extraction.export_figures:13:63'), **{f'Case 186 Fig. {number}': _piping_reference('extraction.export_figures:14:34') + number for number in range(_piping_reference('extraction.export_figures:14:67'), _piping_reference('extraction.export_figures:14:70'))}}
CONTINUATIONS = {'IP-3.4.3-1': (_piping_reference('extraction.export_figures:16:32'),)}
SHARED_PAGE_IMAGE_OWNER = _piping_reference('extraction.export_figures:18:26')
FLAW_SPACING_RULES = _piping_reference('extraction.export_figures:20:21')
FLAW_SURFACE_CLEARANCE_RULES = _piping_reference('extraction.export_figures:39:31')
ALIGNED_FLAW_RULES = _piping_reference('extraction.export_figures:53:21')
PANELS = _piping_reference('extraction.export_figures:61:9')

def lookup(db, label, page):
    native_label = label.rsplit(' ', 1)[-1]
    captions = [dict(row) for row in db.execute("SELECT id,x0,top,x1,bottom,json_extract(payload_json,'$.text') AS text\n           FROM candidate WHERE kind='figure_caption' AND pdf_page=? AND native_label=?\n           ORDER BY top,x0,id", (page, native_label))]
    images = [dict(row) for row in db.execute("SELECT ordinal,x0,top,x1,bottom FROM geometry\n           WHERE pdf_page=? AND kind='image' ORDER BY top,x0,ordinal", (page,))]
    source = dict(db.execute('SELECT pdf_page,printed_label,image_path,image_sha256 FROM page WHERE pdf_page=?', (page,)).fetchone())
    anchors = []
    if not captions:
        words = db.execute("SELECT ordinal,x0,top,x1,bottom,json_extract(content_json,'$.text') AS text\n                              FROM geometry WHERE pdf_page=? AND kind='word' ORDER BY ordinal", (page,)).fetchall()
        for first, second in zip(words, words[1:]):
            pair = (first['text'], second['text'])
            if pair == ('Fig.', native_label):
                method = 'adjacent_words'
            elif pair == (native_label[::-_piping_reference_rc3('rc3:extraction.export_figures:54:42')], '.giF') and f'Fig. {native_label}' in db.execute('SELECT text_stream FROM page WHERE pdf_page=?', (page,)).fetchone()[0]:
                method = 'reversed_words_confirmed_in_text_stream'
            else:
                continue
            anchors.append({'word_ordinals': [first['ordinal'], second['ordinal']], 'method': method, 'bbox': [min(first['x0'], second['x0']), min(first['top'], second['top']), max(first['x1'], second['x1']), max(first['bottom'], second['bottom'])]})
    return {**source, 'caption_candidates': captions, 'label_anchors': anchors, 'page_image_regions': images, 'region_status': 'page_context'}

def export(folder, index):
    figures = {label: (int(page), title) for label, title, page in TOC.findall(index.read_text(encoding='utf-8-sig'))}
    figures.update({label: (page, None) for label, page in SUPPLEMENT.items()})
    images_by_page = {}
    with (folder / 'embedded_images.jsonl').open(encoding='utf-8-sig') as stream:
        for asset in map(json.loads, stream):
            images_by_page.setdefault(asset['pdf_page'], []).append(asset)
    labels_by_page = {}
    for label, (page, _) in figures.items():
        for number in (page, *CONTINUATIONS.get(label, ())):
            labels_by_page.setdefault(number, []).append(label)
    with closing(sqlite3.connect((folder / 'staging.sqlite').resolve().as_uri() + '?mode=ro', uri=True)) as db, (folder / 'figure_index.jsonl').open('w', encoding='utf8', newline='\n') as output:
        db.row_factory = sqlite3.Row
        for label, (page, title) in sorted(figures.items(), key=lambda item: item[1][0]):
            occurrences = [lookup(db, label, number) for number in (page, *CONTINUATIONS.get(label, ()))]
            for occurrence in occurrences:
                number = occurrence['pdf_page']
                if label in FLAW_SPACING_RULES:
                    occurrence['flaw_spacing_rules'] = [{'example': example, 'spacing_key': spacing, 'depth_terms': depths, 'limit_operation': 'max', 'operator': '<='} for example, spacing, depths in FLAW_SPACING_RULES[label]]
                    occurrence['flaw_surface_clearance_rules'] = [{'example': example, 'clearance_key': clearance, 'depth_term': depth, 'multiplier': _piping_reference_rc3('rc3:extraction.export_figures:96:39'), 'operator': '>='} for example, clearance, depth in FLAW_SURFACE_CLEARANCE_RULES[label]]
                if label == 'Case 186 Fig. 5':
                    occurrence['aligned_flaw_rules'] = [{'note': note, 'plane_interval': planes, 'depth_terms': depths, 'allowable_terms': allowables, 'divisor': divisor, 'operator': '<=', 'bbox': bbox} for note, planes, depths, allowables, divisor, bbox in ALIGNED_FLAW_RULES]
                panels = PANELS.get((label, number))
                if panels:
                    occurrence['panels'] = [{'panel_id': panel_id, 'category': category, 'bbox': bbox, 'status': 'visually_reviewed_region'} for panel_id, category, bbox in panels]
                assets = images_by_page.get(number, [])
                regions = occurrence['page_image_regions']
                labels = labels_by_page[number]
                if len(assets) != 1 or len(regions) != 1:
                    continue
                if len(labels) == 1:
                    method = 'single_figure_and_image_on_page'
                elif SHARED_PAGE_IMAGE_OWNER.get(number) == label:
                    caption, = occurrence['caption_candidates']
                    gap = regions[0]['top'] - caption['bottom']
                    if not 0 <= gap <= _piping_reference_rc3('rc3:extraction.export_figures:122:39'):
                        raise ValueError(f'Page {number}: image no longer follows the expected caption')
                    method = 'image_below_caption_on_shared_page'
                else:
                    continue
                occurrence['embedded_image'] = {'asset': assets[_piping_reference_rc3('rc3:extraction.export_figures:127:64')], 'region': regions[_piping_reference_rc3('rc3:extraction.export_figures:127:86')], 'method': method}
            output.write(json.dumps({'figure_id': label, 'pdf_page': page, 'toc_title': title, 'occurrences': occurrences, 'status': 'panel_review_pending'}, ensure_ascii=False) + '\n')
    print(len(figures))
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('index', type=Path)
    args = parser.parse_args()
    export(args.folder, args.index)
