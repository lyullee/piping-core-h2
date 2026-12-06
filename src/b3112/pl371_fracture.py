"""Common brittle-fracture and ductile-arrest checks under PL-3.7.1(b)."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension
from .pl25_thermal import _temperature_f

@owned_record
@dataclass(frozen=True)
class HeatToughnessEvidence:
    heat_id: str
    brittle_specimen_kind: str
    brittle_shear_percentages: tuple
    brittle_test_temperature_f: Fraction
    ductile_full_size_cvn_energies_ft_lb: tuple
    ductile_test_temperature_f: Fraction
    api_5l_annex_g_and_minimum_specimen_sizes_met: bool | None = None

@owned_record
@dataclass(frozen=True)
class ToughnessReview:
    fracture_control_required: bool
    brittle_max_test_temperature_f: Fraction
    ductile_max_test_temperature_f: Fraction
    minimum_mean_ductile_cvn_ft_lb: Decimal
    findings: tuple[Finding, ...]
    pipe_test_disposition: str = 'testing_required'

@owned_record
@dataclass(frozen=True)
class WeldCharpySpecimen:
    energy_ft_lb: Fraction
    test_temperature_f: Fraction
    subsize_fracture_area_in2: Fraction | None = None

def _result(field, paragraph, value):
    return Finding(field, 'PL-3.7.1(b)' + paragraph, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 152)

def review_option_a_weld_charpy(*, pipe_od_in, lowest_service_metal_temperature_f, weld_metal: tuple[WeldCharpySpecimen, ...] | None=None, heat_affected_zone: tuple[WeldCharpySpecimen, ...] | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    large = _dimension(pipe_od_in, 'pipe OD') > 56
    max_temperature = min(32, _temperature_f(lowest_service_metal_temperature_f))
    full_limit, subsize_limit = _piping_reference('b3112.pl371_fracture:61:32') if large else _piping_reference('b3112.pl371_fracture:61:56')
    clause = '(1)(-f)'
    findings = []
    for zone, specimens in (('weld_metal', weld_metal), ('heat_affected_zone', heat_affected_zone)):
        if specimens is not None and (type(specimens) not in (tuple, list) or any((not isinstance(x, WeldCharpySpecimen) for x in specimens))):
            raise ValueError('Provide a tuple or list of WeldCharpySpecimen records')
        count_ok = None if specimens is None else len(specimens) == 3
        findings.append(_result(f'{zone}.three_specimens', clause, count_ok))
        for index, specimen in enumerate(specimens or (), 1):
            energy = _dimension(specimen.energy_ft_lb, _piping_reference_rc3('rc3:b3112.pl371_fracture:72:55'), allow_zero=True)
            area = specimen.subsize_fracture_area_in2
            minimum = full_limit if area is None else subsize_limit * _dimension(area, _piping_reference_rc3('rc3:b3112.pl371_fracture:74:87'))
            findings.append(_result(f'{zone}.{index}.energy', clause + ('(-2)' if large else '(-1)'), energy >= minimum))
            findings.append(_result(f'{zone}.{index}.temperature', clause, _temperature_f(specimen.test_temperature_f) <= max_temperature))
    return tuple(findings)

def review_fracture_strength_limits(*, option: str, pipe_maximum_uts_ksi=None, weld_metal_maximum_uts_ksi=None, smys_ksi=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if type(option) is not str or option not in ('A', 'B'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl371_fracture:87:25'))
    limits = _piping_reference('b3112.pl371_fracture:86:13') if option == 'A' else _piping_reference('b3112.pl371_fracture:86:50')
    paragraphs = ('(1)(-c)', '(1)(-d)', '(1)(-e)') if option == 'A' else ('(2)(-f)', '(2)(-g)', '(2)(-h)')
    return tuple((_result(field, paragraph, None if value is None else _dimension(value, field) <= limit) for (field, value), paragraph, limit in zip((('pipe_maximum_uts', pipe_maximum_uts_ksi), ('weld_metal_maximum_uts', weld_metal_maximum_uts_ksi), ('smys', smys_ksi)), paragraphs, limits, strict=True)))

def fracture_control_required(*, design_hoop_stress_ksi, smys_ksi) -> bool:
    """Return whether PL-3.7.1(b) requires a fracture propagation control method."""
    hoop = _dimension(design_hoop_stress_ksi, _piping_reference_rc3('rc3:b3112.pl371_fracture:102:46'), allow_zero=True)
    smys = _dimension(smys_ksi, 'SMYS')
    return hoop > Fraction(_piping_reference_rc3('rc3:b3112.pl371_fracture:104:27'), _piping_reference_rc3('rc3:b3112.pl371_fracture:104:30')) * smys

def review_fracture_control_method(*, design_hoop_stress_ksi, smys_ksi, method: str | None=None, adequate_pipe_ductility: bool | None=None, other_method_controls_propagation: bool | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    required = fracture_control_required(design_hoop_stress_ksi=design_hoop_stress_ksi, smys_ksi=smys_ksi)
    methods = {'fracture_toughness_criterion': ('adequate_pipe_ductility', adequate_pipe_ductility), 'other_method': ('other_method_controls_propagation', other_method_controls_propagation)}
    if method is not None and (type(method) is not str or method not in methods):
        raise ValueError('Unknown fracture control method')
    if any((value is not None and type(value) is not bool for _, value in methods.values())):
        raise ValueError('Fracture control evidence must be bool or None')
    clause = 'PL-3.7.1(b)'
    if not required:
        return (Finding('fracture_control_method_specified', clause, 'not_applicable', _piping_reference_rc3('rc3:b3112.pl371_fracture:124:87')),)
    if method is None:
        return (Finding('fracture_control_method_specified', clause, 'needs_evidence', _piping_reference_rc3('rc3:b3112.pl371_fracture:126:87')),)
    field, evidence = methods[method]
    status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[evidence]
    return (Finding('fracture_control_method_specified', clause, 'met', _piping_reference_rc3('rc3:b3112.pl371_fracture:129:72')), Finding(field, clause, status, _piping_reference_rc3('rc3:b3112.pl371_fracture:130:43')))

def review_material_purchase_requirements(*, tensile_requirements_in_purchase_specification: bool | None=None, psl2_chemical_requirements_met: bool | None=None, psl2_tensile_requirements_met: bool | None=None) -> tuple[Finding, ...]:
    """Review supplied purchase and material evidence under PL-3.7.1(b)."""
    evidence = {'tensile_requirements_in_purchase_specification': tensile_requirements_in_purchase_specification, 'psl2_chemical_requirements_met': psl2_chemical_requirements_met, 'psl2_tensile_requirements_met': psl2_tensile_requirements_met}
    if any((value is not None and type(value) is not bool for value in evidence.values())):
        raise ValueError('Material purchasing evidence must be bool or None')
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    return tuple((Finding(field, 'PL-3.7.1(b)', statuses[value], 151) for field, value in evidence.items()))

def review_pipe_toughness(*, option: str, pipe_od_in, nominal_wall_in, design_hoop_stress_ksi, smys_ksi, lowest_service_metal_temperature_f, gas_pressure_test: bool, lowest_gas_test_metal_temperature_f=None, heats: tuple[HeatToughnessEvidence, ...]=(), all_required_heats_represented: bool | None=None) -> ToughnessReview:
    """See the public API and extraction documentation."""
    if type(option) is not str or option not in ('A', 'B') or type(gas_pressure_test) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl371_fracture:163:25'))
    if all_required_heats_represented is not None and type(all_required_heats_represented) is not bool:
        raise ValueError('Heat coverage evidence must be bool or None')
    if type(heats) not in (tuple, list) or any((not isinstance(h, HeatToughnessEvidence) for h in heats)):
        raise ValueError('Provide a tuple or list of HeatToughnessEvidence records')
    ids = []
    shear_limits = _piping_reference('b3112.pl371_fracture:167:19')
    for heat in heats:
        if type(heat.heat_id) is not str or not heat.heat_id.strip():
            raise ValueError('Heat IDs must be nonempty native text')
        ids.append(heat.heat_id)
        if type(heat.brittle_specimen_kind) is not str or heat.brittle_specimen_kind not in shear_limits:
            raise ValueError('Unknown brittle specimen kind')
        if type(heat.brittle_shear_percentages) not in (tuple, list) or type(heat.ductile_full_size_cvn_energies_ft_lb) not in (tuple, list):
            raise ValueError('Heat shear and energy measurements must be tuples or lists')
        for value in heat.brittle_shear_percentages:
            if _dimension(value, 'shear percentage', allow_zero=True) > 100:
                raise ValueError('Shear percentage must not exceed 100')
        for value in heat.ductile_full_size_cvn_energies_ft_lb:
            _dimension(value, _piping_reference_rc3('rc3:b3112.pl371_fracture:182:30'), allow_zero=True)
        _temperature_f(heat.brittle_test_temperature_f)
        _temperature_f(heat.ductile_test_temperature_f)
        if heat.api_5l_annex_g_and_minimum_specimen_sizes_met is not None and type(heat.api_5l_annex_g_and_minimum_specimen_sizes_met) is not bool:
            raise ValueError('Annex G and specimen-size evidence must be bool or None')
    if len(set(ids)) != len(ids):
        raise ValueError('Heat IDs must be unique')
    if lowest_gas_test_metal_temperature_f is not None:
        _temperature_f(lowest_gas_test_metal_temperature_f)
    diameter = _dimension(pipe_od_in, 'pipe OD')
    wall = _dimension(nominal_wall_in, _piping_reference_rc3('rc3:b3112.pl371_fracture:192:39'))
    hoop = _dimension(design_hoop_stress_ksi, _piping_reference_rc3('rc3:b3112.pl371_fracture:193:46'), allow_zero=True)
    required = fracture_control_required(design_hoop_stress_ksi=hoop, smys_ksi=smys_ksi)
    ductile_temp = min(Fraction(_piping_reference_rc3('rc3:b3112.pl371_fracture:195:32')), _temperature_f(lowest_service_metal_temperature_f))
    brittle_temp = ductile_temp
    if gas_pressure_test:
        brittle_temp = min(brittle_temp, _temperature_f(lowest_gas_test_metal_temperature_f))
    with localcontext(Context(prec=34)) as context:

        def dec(value):
            return Decimal(value.numerator) / Decimal(value.denominator)
        energy = Decimal(_piping_reference_rc3('rc3:b3112.pl371_fracture:202:25')) * context.power(dec(diameter * wall / 2), Decimal(_piping_reference_rc3('rc3:b3112.pl371_fracture:202:84'))) * dec(hoop ** 2)
    findings = []
    if required and diameter >= Fraction(_piping_reference_rc3('rc3:b3112.pl371_fracture:204:41'), _piping_reference_rc3('rc3:b3112.pl371_fracture:204:44')):

        def add(name, paragraph, value, page=152):
            if value is not None and type(value) is not bool:
                raise ValueError(f'{name} must be bool or None')
            findings.append(Finding(name, paragraph, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], page))
        brittle = 'PL-3.7.1(b)(1)(-a)' if option == 'A' else 'PL-3.7.1(b)(2)(-d)'
        ductile = _piping_reference_rc3('rc3:b3112.pl371_fracture:212:18') if option == 'A' else 'PL-3.7.1(b)(2)(-e)'
        add('all_required_heats_represented', 'PL-3.7.1(b)', all_required_heats_represented if heats else None)
        for heat in heats:
            shear = tuple((_dimension(value, 'shear percentage', allow_zero=True) for value in heat.brittle_shear_percentages))
            if any((value > 100 for value in shear)):
                raise ValueError('Shear percentage must not exceed 100')
            sufficient = bool(shear) and (heat.brittle_specimen_kind == 'drop_weight_tear' or len(shear) == 3)
            add(f'{heat.heat_id}.brittle_shear', brittle, sum(shear) >= len(shear) * shear_limits[heat.brittle_specimen_kind] if sufficient else None)
            add(f'{heat.heat_id}.brittle_temperature', brittle, _temperature_f(heat.brittle_test_temperature_f) <= brittle_temp, 151 if option == 'A' else 152)
            add(f'{heat.heat_id}.ductile_temperature', ductile, _temperature_f(heat.ductile_test_temperature_f) <= ductile_temp)
            values = tuple((_dimension(value, _piping_reference_rc3('rc3:b3112.pl371_fracture:224:45'), allow_zero=True) for value in heat.ductile_full_size_cvn_energies_ft_lb))
            mean = sum(values) / len(values) if values else None
            meets = None if mean is None else mean ** 100 >= (Fraction(_piping_reference_rc3('rc3:b3112.pl371_fracture:229:41'), _piping_reference_rc3('rc3:b3112.pl371_fracture:229:44')) * hoop ** 2) ** 100 * (diameter * wall / 2) ** 39
            add(f'{heat.heat_id}.ductile_cvn', ductile, meets)
            add(f'{heat.heat_id}.annex_g_and_specimen_sizes', 'PL-3.7.1(b)', heat.api_5l_annex_g_and_minimum_specimen_sizes_met)
    disposition = 'below_hoop_stress_trigger' if not required else 'small_pipe_test_exception' if diameter < Fraction(_piping_reference_rc3('rc3:b3112.pl371_fracture:234:70'), _piping_reference_rc3('rc3:b3112.pl371_fracture:234:73')) else 'testing_required'
    return ToughnessReview(required, brittle_temp, ductile_temp, energy, tuple(findings), disposition)
