"""Extract the printed Appendix II catalog from its three source columns."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
HEADERS = {'AISCPublication': 'AISC', 'ASMEStandards': 'ASME', 'ASNTStandard': 'ASNT', 'ASQStandards': 'ASQ', 'APIRecommendedPractice': 'API', 'APISpecifications': 'API', 'APIStandards': 'API', 'ASCEStandard': 'ASCE', 'ASMEBoilerandPressureVesselCode': 'ASME BPVC', 'ASTMSpecifications': 'ASTM', 'GTIStandard': 'GTI', 'MSSStandardPractices': 'MSS', 'AWSStandard': 'AWS', 'AWWAStandard': 'AWWA', 'CDAPublication': 'CDA', 'CGAPublications': 'CGA', 'CSAPublications': 'CSA', 'EJMAPublication': 'EJMA', 'NACEPublications': 'NACE', 'NFPASpecifications': 'NFPA', 'PFIStandards': 'PFI', 'SAESpecifications': 'SAE'}
ISSUE = re.compile(_piping_reference_rc3('rc3:extraction.export_standards:20:19'))
DATES = re.compile(_piping_reference_rc3('rc3:extraction.export_standards:21:19'))
NUMBERED_EDITION = re.compile(_piping_reference_rc3('rc3:extraction.export_standards:22:30'))
CONTINUED = _piping_reference('extraction.export_standards:21:12')
UNDATED = _piping_reference('extraction.export_standards:24:10')

def parse_page(fragment):
    page = fragment['pdf_page']
    split = _piping_reference('extraction.export_standards:35:12') if page == _piping_reference_rc3('rc3:extraction.export_standards:31:78') else _piping_reference('extraction.export_standards:35:43')
    for col, (low, high) in enumerate(zip((_piping_reference_rc3('rc3:extraction.export_standards:32:43'), *split), (*split, _piping_reference_rc3('rc3:extraction.export_standards:32:64')), strict=True)):
        org = None
        records = []
        for row in fragment['rows']:
            words = [word for word in row if low <= word['x0'] < high]
            if not words:
                continue
            raw = ''.join((word['text'] for word in words))
            if raw.startswith(_piping_reference_rc3('rc3:extraction.export_standards:40:30')):
                break
            if raw == str(page - _piping_reference_rc3('rc3:extraction.export_standards:42:33')):
                continue
            if raw.startswith(_piping_reference_rc3('rc3:extraction.export_standards:44:30')):
                org = 'ASME BPVC'
                continue
            header = raw.split('(Cont', 1)[0]
            if header in HEADERS:
                org = HEADERS[header]
                continue
            if not org or raw == _piping_reference_rc3('rc3:extraction.export_standards:51:33'):
                continue
            if records and any((records[-1]['raw_token'].startswith(start) and raw.startswith(end) for start, end in CONTINUED | {('M016', '9thEdition')})):
                records[-1]['raw_token'] += raw
                records[-1]['source_lines'].append(words)
            else:
                records.append({'organization': org, 'pdf_page': page, 'column': col, 'raw_token': raw, 'source_lines': [words]})
        for record in records:
            raw = record['raw_token']
            org = record['organization']
            mss_undated = org == 'MSS' and re.fullmatch(_piping_reference_rc3('rc3:extraction.export_standards:63:56'), raw) is not None
            match = None if mss_undated else ISSUE.search(raw)
            number = raw[:match.start()] if match else raw
            if org == 'AISC':
                number = 'M016'
            if org in {'API', 'ASCE', 'NFPA'}:
                number = number.removeprefix(org)
            edition_token = match[1] or match[_piping_reference_rc3('rc3:extraction.export_standards:70:47')] if match else None
            edition_year = None
            numbered = NUMBERED_EDITION.search(raw)
            edition_number = numbered[1] if numbered else None
            if numbered and number.endswith(numbered[0]):
                number = number[:-len(numbered[0])]
            policy = 'edition_in_effect_when_specified' if org.startswith(_piping_reference_rc3('rc3:extraction.export_standards:76:75')) else 'printed_token' if match else 'source_review_required'
            if org == 'AISC' and raw == _piping_reference_rc3('rc3:extraction.export_standards:78:40'):
                edition_token, edition_year, policy = ('9th Edition', _piping_reference_rc3('rc3:extraction.export_standards:79:69'), 'printed_token')
                edition_number = '9th'
            elif numbered and edition_token is not None and (len(edition_token) == _piping_reference_rc3('rc3:extraction.export_standards:81:82')):
                edition_year = edition_token
            elif org == 'CDA' and raw == _piping_reference_rc3('rc3:extraction.export_standards:83:41'):
                number, policy = ('CopperTubeHandbook', 'latest_publication')
            elif mss_undated or (edition_token is None and number in UNDATED.get(org, ())):
                policy = 'no_edition_printed'
            record.update(designation_candidate=number, edition_token_candidate=edition_token, edition_year_candidate=edition_year, edition_number_candidate=edition_number, supplemental_date_tokens=[{'prefix': kind, 'year': year} for kind, year in DATES.findall(raw)], edition_policy=policy, status='unreviewed')
            yield record

def export(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf8') as stream:
        rows = [record for line in stream if (fragment := json.loads(line))['table_label'] == _piping_reference_rc3('rc3:extraction.export_standards:101:94') for record in parse_page(fragment)]
    (folder / 'appendix_ii_standards.json').write_text(json.dumps(rows, ensure_ascii=False, indent=_piping_reference_rc3('rc3:extraction.export_standards:104:52')) + '\n', encoding='utf8')
    print(len(rows))
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
