"""Record the visually identified axis ticks of raster Fig. GR-2.1.2-1."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from fractions import Fraction
from pathlib import Path
AXES = _piping_reference('extraction.export_minimum_temperature_axes:8:7')
TRACE = _piping_reference('extraction.export_minimum_temperature_axes:25:8')

def interpolate(points, value):
    for (left, low), (right, high) in zip(points, points[1:]):
        if left <= value <= right:
            return low + (high - low) * (value - left) / (right - left)
    return None

def compare_printed_rows(folder):
    thickness_axis = [(Fraction(value), Fraction(x)) for value, x, _ in AXES['thickness_in']]
    temperature_axis = [(Fraction(y), Fraction(value)) for value, _, y in AXES['temperature_f']]
    with (folder / 'gr_minimum_temperatures.jsonl').open(encoding='utf-8-sig') as stream:
        for row in map(json.loads, stream):
            x = interpolate(thickness_axis, Fraction(row['thickness_in']))
            if x is None:
                continue
            y = interpolate(TRACE[row['curve']], x)
            if y is None:
                continue
            estimate = interpolate(temperature_axis, y)
            if estimate is None:
                continue
            printed = Fraction(row['temperature_f'])
            yield {'curve': row['curve'], 'thickness_in': row['thickness_in'], 'printed_temperature_f': row['temperature_f'], 'estimated_temperature_f': str(round(float(estimate), _piping_reference_rc3('rc3:extraction.export_minimum_temperature_axes:42:70'))), 'difference_f': str(round(float(estimate - printed), _piping_reference_rc3('rc3:extraction.export_minimum_temperature_axes:43:69'))), 'x_px': str(round(float(x), _piping_reference_rc3('rc3:extraction.export_minimum_temperature_axes:44:44'))), 'y_px': str(round(float(y), _piping_reference_rc3('rc3:extraction.export_minimum_temperature_axes:44:77'))), 'table_pdf_page': row['pdf_page'], 'table_source_words': row['source_words']}

def minimum_temperature_axes(folder):
    with (folder / 'embedded_images.jsonl').open(encoding='utf-8-sig') as stream:
        source, = (row for row in map(json.loads, stream) if row['pdf_page'] == _piping_reference_rc3('rc3:extraction.export_minimum_temperature_axes:51:80'))
    expected_sha256 = _piping_reference_rc3('rc3:extraction.export_minimum_temperature_axes:52:22')
    if source['raw_stream_sha256'] != expected_sha256 or (source['width_px'], source['height_px']) != _piping_reference('extraction.export_minimum_temperature_axes:77:102'):
        raise ValueError('Unexpected Fig. GR-2.1.2-1 raster image')
    return {'figure_id': 'GR-2.1.2-1', 'pdf_page': _piping_reference_rc3('rc3:extraction.export_minimum_temperature_axes:56:47'), 'source_image': source, 'coordinate_system': 'pixel coordinates from top-left', 'status': 'visually_estimated_axis_ticks', 'axes': {axis: [{'value': value, 'x_px': x, 'y_px': y} for value, x, y in points] for axis, points in AXES.items()}, 'curve_traces': {curve: [{'x_px': x, 'y_px': y} for x, y in points] for curve, points in TRACE.items()}, 'trace_status': 'approximate_samples_for_review', 'printed_table_comparisons': list(compare_printed_rows(folder))}

def export(folder):
    (folder / 'minimum_temperature_axes.jsonl').write_text(json.dumps(minimum_temperature_axes(folder), ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
