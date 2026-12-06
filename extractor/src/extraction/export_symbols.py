"""Extract Appendix IV symbol rows, subscripts, units, and source references."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from collections import Counter
from pathlib import Path
PAGE_184_GLYPHS = {'(cid:4)': 'α', '(cid:6)': 'β', '(cid:3)T': 'ΔT', '(cid:9)': 'ϕ'}
OVERBAR_DEFINITIONS = {'Nominalwallthicknessofpipe', 'Nominalbranchpipewallthickness', 'Nominalheaderpipewallthickness', 'Nominalthicknessofreinforcingringorsaddle', 'Nominalwallthickness,thinnerofcomponentsjoinedbybuttweld'}

def parse(fragment):
    page = fragment['pdf_page']
    shift = 0 if page % _piping_reference_rc3('rc3:extraction.export_symbols:22:24') else -_piping_reference_rc3('rc3:extraction.export_symbols:22:32')
    symbol_end, si_start, us_start = (value + shift for value in _piping_reference('extraction.export_symbols:21:65'))
    active = None
    entries, notes = ([], [])
    started = False
    in_notes = False
    for row in fragment['rows']:
        raw = ' '.join((w['text'] for w in row))
        if re.match(_piping_reference_rc3('rc3:extraction.export_symbols:30:20'), raw):
            in_notes = True
        if in_notes:
            if raw != str(page - _piping_reference_rc3('rc3:extraction.export_symbols:33:33')):
                notes.append({'raw_text': raw, 'words': row})
            continue
        left = [w for w in row if w['x0'] < symbol_end]
        definition = [w for w in row if symbol_end <= w['x0'] < si_start]
        si = [w for w in row if si_start <= w['x0'] < us_start]
        us = [w for w in row if w['x0'] >= us_start]
        if left and definition and si and us and (left[0]['text'] != _piping_reference_rc3('rc3:extraction.export_symbols:40:68')):
            if left[0]['top'] < _piping_reference_rc3('rc3:extraction.export_symbols:41:32'):
                continue
            started = True
            active = {'pdf_page': page, 'symbol_tokens': left, 'subscript_tokens': [], 'definition_lines': [definition], 'si_tokens': si, 'us_tokens': us, 'review_status': 'unreviewed'}
            entries.append(active)
        elif started and active:
            baseline = active['symbol_tokens'][0]['top']
            if left and min((w['top'] for w in left)) - baseline <= _piping_reference_rc3('rc3:extraction.export_symbols:50:66'):
                active['subscript_tokens'].extend(left)
            if definition and raw != str(page - _piping_reference_rc3('rc3:extraction.export_symbols:52:48')):
                active['definition_lines'].append(definition)
    for i, entry in enumerate(entries, 1):
        base = ''.join((w['text'] for w in entry['symbol_tokens']))
        subscript = ''.join((w['text'] for w in entry['subscript_tokens']))
        entry['id'] = f'IV:{page}:{i}'
        entry['printed_symbol_tokens'] = base + ('_' + subscript if subscript else '')
        definition = ''.join((w['text'] for w in entry['definition_lines'][0]))
        if page == _piping_reference_rc3('rc3:extraction.export_symbols:60:19') and definition in OVERBAR_DEFINITIONS and (base == 'T'):
            base = 'T̄'
        if page == _piping_reference_rc3('rc3:extraction.export_symbols:62:19'):
            base = PAGE_184_GLYPHS.get(base, base)
        entry['symbol'] = base + ('_' + subscript if subscript else '')
        entry['si_unit'] = ' '.join((w['text'] for w in entry['si_tokens']))
        entry['us_unit'] = ' '.join((w['text'] for w in entry['us_tokens']))
        entry['unmapped_symbol'] = '(cid:' in entry['symbol']
    return {'pdf_page': page, 'entries': entries, 'notes': notes}

def export(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf8') as stream:
        pages = [parse(row) for line in stream if (row := json.loads(line))['table_label'] == _piping_reference_rc3('rc3:extraction.export_symbols:73:94')]
    if [page['pdf_page'] for page in pages] != list(range(_piping_reference_rc3('rc3:extraction.export_symbols:74:58'), _piping_reference_rc3('rc3:extraction.export_symbols:74:63'))):
        raise ValueError('Expected Appendix IV pages 181–184')
    counts = Counter((entry['symbol'] for page in pages for entry in page['entries']))
    for page in pages:
        for entry in page['entries']:
            entry['shared_symbol'] = counts[entry['symbol']] > 1
    (folder / 'appendix_iv_symbols.json').write_text(json.dumps(pages, ensure_ascii=False, indent=_piping_reference_rc3('rc3:extraction.export_symbols:81:53')) + '\n', encoding='utf8')
    print([len(page['entries']) for page in pages])
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
