"""Complete reviewed source transcription query, separate from calculations."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import hashlib
import json
from copy import deepcopy
from .figure_metadata import PROFILE
from .figure_source_details_data import PAYLOAD_JSON, PAYLOAD_SHA256
from .source_binding import SourceRef

def _add_verified_source_corrections(reviews):
    """Keep original manuals while exposing a separately verified correction."""
    corrected = False
    for row in reviews:
        if (row['figure_id'], row['pdf_page']) != ('Case 186 Fig. 2', _piping_reference_rc3('rc3:b3112.figure_source_details:17:66')):
            continue
        if row['provenance']['manual_sha256'] != 'ca74646828d77749edc0f17136c4f0ab4eeb19ce694d3e059c0274564ff8c25c':
            raise ValueError('Fig2 manual revision changed; review the source correction before reuse')
        original = row['transcription']
        labels = original['graphic_labels']
        matches = [i for i, label in enumerate(labels) if label.get('text') == 'd′_1' and label.get('source_case_group') == 'subsurface_flaw_3']
        if len(matches) != 1:
            raise ValueError('Fig2 original manual correction target differs')
        index, = matches
        condition = _piping_reference_rc3('rc3:b3112.figure_source_details:24:18')
        if original['conditions'].count(condition) != 1:
            raise ValueError('Fig2 original manual condition differs')
        derived = deepcopy(original)
        derived['graphic_labels'][index].update(text='d_1', source_case_group='surface_flaw_1', visual_window_pdf_points=_piping_reference('b3112.figure_source_details:26:37'), localization_scope='Verified original PDF glyph window; plain d1 leader belongs to Surface flaw1')
        derived['conditions'][original['conditions'].index(condition)] = _piping_reference_rc3('rc3:b3112.figure_source_details:31:12')
        observation = dict(id='CASE186-FIG2-PLAIN-D1', pdf_page=264, source_document_sha256=PROFILE[1], original_manual_sha256=row['provenance']['manual_sha256'], original_manual_symbol='d′_1', printed_symbol='d1', original_manual_group='subsurface_flaw_3', corrected_source_group='surface_flaw_1', graphic_label_index=index, glyph_window_pdf_points=_piping_reference('b3112.figure_source_details:34:36'), original_pdf_glyphs=('d', _piping_reference_rc3('rc3:b3112.figure_source_details:36:116')), scope='One plain symbol and its source-group/condition attribution; no geometry calculation or engineering approval')
        row['source_corrected_transcription'] = derived
        row['source_corrections'] = (observation,)
        corrected = True
    return corrected

def figure_source_details(source, label, *, pdf_page=None):
    if type(label) is not str or not label or label.strip() != label:
        raise ValueError('Figure label must be an exact nonempty string')
    if pdf_page is not None and (type(pdf_page) is not int or pdf_page < _piping_reference_rc3('rc3:b3112.figure_source_details:47:71')):
        raise ValueError('PDF page must be a positive integer or None')
    attributes = ('edition', 'sha256', 'verified_catalog_sha256', 'verified_staging_sha256')
    profile = tuple((getattr(source, name, None) for name in attributes))
    if any((type(value) is not str for value in profile)) or profile != PROFILE:
        raise ValueError('Reviewed source details require the complete verified2014 source profile')
    if hashlib.sha256(PAYLOAD_JSON.encode()).hexdigest() != PAYLOAD_SHA256:
        raise ValueError('Reviewed figure source package digest mismatch')
    reviews = [r for r in json.loads(PAYLOAD_JSON) if r['figure_id'] == label and (pdf_page is None or r['pdf_page'] == pdf_page)]
    if not reviews:
        raise KeyError((label, pdf_page))
    corrected = _add_verified_source_corrections(reviews)
    pages = tuple((r['pdf_page'] for r in reviews))
    release = dict(zip(('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256'), profile))
    digest = hashlib.sha256(json.dumps(reviews, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    reference = SourceRef('independent_figure_source_details/1', label, (label,), pages, tuple(reviews), digest, release, aliases=dict(transcription_method='preserved_independent_manual_review', qualification='source_only_not_geometry_WPS_measurement_or_engineering_approval', **{'separate_source_corrections': True} if corrected else {}))
    return dict(schema='b3112.figure-source-details/1', figure_id=label, pdf_pages=pages, reviews=reviews, source_ref=reference, source_package_sha256=PAYLOAD_SHA256, engineering_approved=False, scope='Original manual labels, notes, conditions, roles and locators; historical gaps retained. No automatic PDF extraction, parametric geometry or engineering acceptance inferred.' + (' Original transcription is retained; use source_corrected_transcription for the separately verified symbol correction.' if corrected else ''))
