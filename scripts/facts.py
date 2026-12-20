"""Cross-reference and vocabulary checks for the optional, evidence-scoped facts."""

from collections import Counter
from math import fsum, isclose, isfinite
from re import fullmatch


MODULES = ('bibliography', 'classification', 'resources', 'datasets', 'models',
           'conditioning', 'training', 'code', 'worlds', 'proxies', 'evaluations')
MISSING_TERMS = {'unknown', 'not_reported', 'not_applicable'}
COVERAGE_STATUSES = ('unrecorded', 'not_checked', 'partial', 'reviewed', 'not_applicable')


def coverage_counts(papers):
    """Missing coverage stays unrecorded, including on verified legacy papers."""
    result = {module: dict.fromkeys(COVERAGE_STATUSES, 0) for module in MODULES}
    for paper in papers:
        coverage = paper.get('module_coverage')
        for module, counts in result.items():
            review = coverage.get(module) if isinstance(coverage, dict) else None
            status = review.get('status') if isinstance(review, dict) else None
            counts[status if isinstance(status, str) and status in counts else 'unrecorded'] += 1
    return result


def resolve_term(vocabulary, term):
    """Resolve an alias/retired ID to a canonical vocabulary ID, or return None."""
    values = vocabulary.get('values', {})
    mappings = {**vocabulary.get('aliases', {}), **vocabulary.get('retired', {})}
    seen = set()
    while term in mappings:
        if term in seen:
            return None
        seen.add(term)
        term = mappings[term]
    return term if term in values else None


def descendants(vocabulary, term):
    """Include a canonical term and strictly narrower terms; never include parents."""
    term = resolve_term(vocabulary, term)
    if term is None:
        return set()
    result = {term}
    while True:
        found = result | {child for child, parent in vocabulary.get('parents', {}).items() if parent in result}
        if found == result:
            return result
        result = found


def comparison_reference_issues(papers):
    """Detect conflicting stable IDs and explicit self-references in comparison facts."""
    by_arxiv, by_doi = {}, {}
    for paper in papers:
        if paper['arxiv']:
            by_arxiv.setdefault(paper['arxiv'], set()).add(paper['id'])
        for doi in (paper.get('doi'), paper.get('publication', {}).get('doi')):
            if doi:
                by_doi.setdefault(doi.casefold(), set()).add(paper['id'])
    for paper in papers:
        for i, evaluation in enumerate(paper.get('evaluations', [])):
            for j, comparison in enumerate(evaluation.get('comparisons', [])):
                reference = comparison.get('reference', {})
                arxiv = by_arxiv.get(reference.get('arxiv'), set())
                doi = by_doi.get((reference.get('doi') or '').casefold(), set())
                field = f'evaluations.{i}.comparisons.{j}.reference'
                if arxiv and doi and not arxiv & doi:
                    yield paper['id'], field, 'reference', 'Comparison arXiv ID and DOI identify different indexed papers'
                if paper['id'] in arxiv | doi:
                    yield paper['id'], field, 'reference', 'An external comparison cannot reference the source paper itself'


def taxonomy_issues(taxonomy):
    """Yield validation issues independent of individual paper records."""
    vocabularies = taxonomy.get('vocabularies', {})
    if not isinstance(vocabularies, dict):
        yield 'vocabularies', 'taxonomy', 'Expected a vocabulary mapping'
        return
    for name, vocabulary in vocabularies.items():
        field = f'vocabularies.{name}'
        if not isinstance(vocabulary, dict):
            yield field, 'taxonomy', 'Expected a vocabulary definition'
            continue
        values = vocabulary.get('values', {})
        aliases = vocabulary.get('aliases', {})
        retired = vocabulary.get('retired', {})
        parents = vocabulary.get('parents', {})
        definitions = (values, aliases, retired, parents)
        if not isinstance(values, dict) or not values or any(not isinstance(mapping, dict) for mapping in definitions):
            yield field, 'taxonomy', 'Expected nonempty values and optional ID mappings'
            continue
        if any(not isinstance(term, str) or not fullmatch(r'[a-z0-9]+(?:_[a-z0-9]+)*', term)
               for mapping in definitions for term in mapping):
            yield field, 'taxonomy', 'Vocabulary IDs use lowercase snake case'
            continue
        if any(not isinstance(value, str) or not value.strip() for mapping in definitions for value in mapping.values()):
            yield field, 'taxonomy', 'Vocabulary labels and mapping targets must be nonempty strings'
            continue
        if set(values) & (set(aliases) | set(retired)) or set(aliases) & set(retired):
            yield field, 'taxonomy', 'Canonical, alias and retired IDs must be disjoint'
        if ('other' in values) != bool(vocabulary.get('open')):
            yield field, 'taxonomy', 'Only an open vocabulary may contain other'
        for term in (*aliases, *retired):
            if resolve_term(vocabulary, term) is None:
                yield field, 'taxonomy', f'Unresolved or cyclic alias/retired ID: {term}'
        for child, parent in parents.items():
            if not {child, parent} <= values.keys() or {child, parent} & (MISSING_TERMS | {'other'}):
                yield field, 'taxonomy', f'Invalid hierarchy edge: {child} → {parent}'
            seen = {child}
            node = parent
            while node in parents:
                if node in seen:
                    yield field, 'taxonomy', f'Cyclic hierarchy at {node}'
                    break
                seen.add(node)
                node = parents[node]
    task_vocab = vocabularies.get('task', {})
    tasks = set(task_vocab.get('values', {})) if isinstance(task_vocab, dict) and isinstance(task_vocab.get('values', {}), dict) else set()
    groups = taxonomy.get('task_groups', [])
    if not isinstance(groups, list) or any(not isinstance(group, dict) or not isinstance(group.get('id'), str)
            or not isinstance(group.get('tasks'), list) or not all(isinstance(task, str) for task in group['tasks']) for group in groups):
        yield 'task_groups', 'taxonomy', 'Expected task groups with IDs and task ID lists'
        return
    group_ids = [group['id'] for group in groups]
    group_tasks = [task for group in groups for task in group['tasks']]
    if len(set(group_ids)) != len(group_ids) or len(set(group_tasks)) != len(group_tasks) or set(group_tasks) != tasks:
        yield 'task_groups', 'taxonomy', 'Each task must occur in one unique task group'


def validate_facts(paper, taxonomy, check, secure_url):
    """Called after the source schema check, with the legacy fields still intact."""
    vocabularies = taxonomy.get('vocabularies', {})
    verified = paper['verification']['status'] == 'verified'
    coverage = paper.get('module_coverage', {})

    def term(value, vocabulary, path, obj):
        terms = [t for t in obj.get('other_terms', []) if t['vocabulary'] == vocabulary]
        if value is None:
            check(not terms, path, 'other', 'Other terms must describe a field of the same object')
            return
        values = value if isinstance(value, list) else [value]
        allowed = vocabularies.get(vocabulary, {}).get('values', {})
        check(all(v in allowed for v in values), path, 'taxonomy', f'Use canonical IDs from {vocabulary}')
        check(not set(values) & MISSING_TERMS or len(values) == 1, path, 'contradiction',
              'A missing state cannot coexist with other values for the same field')
        check(('other' in values) == bool(terms), path, 'other',
              'Other requires a local original term, reason and evidence; remove unrelated other terms')

    def check_terms(obj, path, mapping):
        for field, vocabulary in mapping.items():
            term(obj.get(field), vocabulary, f'{path}.{field}', obj)
        check(all(t['vocabulary'] in mapping.values() for t in obj.get('other_terms', [])),
              f'{path}.other_terms', 'other', 'Other terms must describe a field of the same object')

    def reviewed(module, path):
        status = coverage.get(module, {}).get('status')
        if verified:
            check(status in ('partial', 'reviewed'), path, 'coverage',
                  f'Published {module} facts require partial or reviewed module coverage')

    # Check provenance on every new nested evidence object, including secondary facts.
    def inspect_evidence(value, path):
        if isinstance(value, list):
            for i, item in enumerate(value):
                inspect_evidence(item, f'{path}.{i}')
        elif isinstance(value, dict):
            if 'evidence' in value:
                evidence = value['evidence']
                check(secure_url(evidence['source']), f'{path}.evidence.source', 'url', 'Expected safe HTTPS URL')
            for key, item in value.items():
                inspect_evidence(item, f'{path}.{key}' if path else key)

    inspect_evidence({k: v for k, v in paper.items() if k != 'resource_status'}, '')
    for module, review in coverage.items():
        term(review.get('scope'), 'coverage_scope', f'module_coverage.{module}.scope', review)
        if verified and review['status'] == 'not_applicable':
            check(bool(review.get('scope') and review.get('evidence')), f'module_coverage.{module}',
                  'coverage', 'A reviewed finding of non-applicability needs a scope and evidence')

    # Object IDs are unique across this paper. References also enforce the target kind.
    objects = {}
    kinds = {}
    groups = {name: paper.get(name, []) for name in ('datasets', 'resources', 'models', 'components', 'worlds', 'proxies', 'code_usage')}
    groups['stages'] = paper.get('training', {}).get('stages', [])
    for kind, group in groups.items():
        kinds[kind] = {}
        for i, item in enumerate(group):
            identifier = item.get('id')
            if identifier is None:
                continue  # Legacy resources and datasets have no local IDs.
            path = f'{"training.stages" if kind == "stages" else kind}.{i}.id'
            check(identifier not in objects, path, 'duplicate', f'Duplicate object ID: {identifier}')
            objects[identifier] = kind
            kinds[kind][identifier] = item

    def reference(identifier, target_kind, path):
        if identifier is None:
            return None
        item = kinds[target_kind].get(identifier)
        check(item is not None, path, 'reference', f'Unknown {target_kind} ID: {identifier}')
        return item

    def scales(records, path):
        if not isinstance(records, list):
            return
        keys = set()
        for i, scale in enumerate(records):
            where = f'{path}.{i}'
            check_terms(scale, where, {'unit':'scale_unit', 'purpose':'dataset_purpose'})
            for field in ('value', 'minimum', 'maximum'):
                if field in scale:
                    value = scale[field]
                    # JavaScript must also be able to read the published numeric value.
                    check(abs(value) <= 2**53-1 and isfinite(value), f'{where}.{field}', 'scale',
                          'Scale must be finite and within the interoperable numeric range')
            if scale['qualifier'] == 'range':
                check(scale['minimum'] <= scale['maximum'], where, 'scale', 'Scale minimum exceeds maximum')
            key = (scale['unit'], scale.get('scope'), scale.get('purpose'))
            check(key not in keys, where, 'duplicate', 'Use a single measure per unit, scope and purpose')
            keys.add(key)

    def resource_reference(identifier, path, allowed):
        item = reference(identifier, 'resources', path)
        if item is not None:
            check(item['kind'] in allowed, path, 'reference',
                  f'Resource kind must be one of {", ".join(sorted(allowed))}')
        return item

    def release(record, path, allowed):
        resource_reference(record.get('resource'), f'{path}.resource', allowed)
        if 'released_on' in record and record.get('evidence'):
            check(record['released_on'] <= record['evidence']['checked'], f'{path}.released_on', 'date',
                  'Release date is later than its evidence check')
        if verified and any(k in record for k in ('released', 'plan', 'released_on')):
            check('evidence' in record, path, 'evidence', 'Published release facts require direct evidence')

    for i, resource in enumerate(groups['resources']):
        path = f'resources.{i}'
        check_terms(resource, path, {'role':'resource_role', 'reachability':'reachability'})
        if 'reachability' in resource:
            check('checked' in resource, path, 'date', 'Link reachability requires a check date')
        if any(k in resource for k in ('role', 'reachability')):
            reviewed('resources', path)
            if verified:
                check('evidence' in resource, path, 'evidence', 'Repository ownership and reachability require direct evidence')

    for i, dataset in enumerate(groups['datasets']):
        path = f'datasets.{i}'
        check_terms(dataset, path, {'access':'dataset_access', 'purpose':'dataset_purpose', 'modalities':'modality'})
        if 'id' in dataset:
            reviewed('datasets', path)
        resource_reference(dataset.get('resource'), f'{path}.resource', {'data'})
        reference(dataset.get('parent'), 'datasets', f'{path}.parent')
        for other in dataset.get('paired_with', []):
            reference(other, 'datasets', f'{path}.paired_with')
            check(other != dataset.get('id'), f'{path}.paired_with', 'reference', 'Dataset cannot be paired with itself')
        active = {dataset.get('id')}
        parent = dataset.get('parent')
        while parent is not None and parent in kinds['datasets']:
            if parent in active:
                check(False, f'{path}.parent', 'reference', 'Cyclic dataset parent reference')
                break
            active.add(parent)
            parent = kinds['datasets'][parent].get('parent')
        scales(dataset.get('scale'), f'{path}.scale')
        subsets = set()
        for j, subset in enumerate(dataset.get('releases', [])):
            where = f'{path}.releases.{j}'
            check(subset['subset'] not in subsets, where, 'duplicate', 'Repeated dataset release subset')
            subsets.add(subset['subset'])
            check_terms(subset, where, {'purpose':'dataset_purpose'})
            release(subset, where, {'data'})
            scales(subset.get('scale'), f'{where}.scale')

    for i, component in enumerate(groups['components']):
        path = f'components.{i}'
        reviewed('resources', path)
        check_terms(component, path, {'kind':'component_kind'})
        allowed = {'weights'} if component['kind'] == 'weights' else ({'data', 'code'} if component['kind'] == 'assets' else {'code'})
        resource_reference(component.get('resource'), f'{path}.resource', allowed | {'code'})
        reference(component.get('model'), 'models', f'{path}.model')
        if 'release' in component:
            release(component['release'], f'{path}.release', allowed)

    for i, model in enumerate(groups['models']):
        path = f'models.{i}'
        reviewed('models', path)
        check_terms(model, path, {'role':'model_role', 'generates':'modality', 'delivery':'delivery'})

    for i, world in enumerate(groups['worlds']):
        path = f'worlds.{i}'
        reviewed('worlds', path)
        check_terms(world, path, {'state_representation':'state_representation','observations':'modality',
                                  'dynamics':'dynamics_authority','interaction':'interaction'})
        reference(world.get('model'), 'models', f'{path}.model')
        for j, feedback in enumerate(world.get('feedback', [])):
            check_terms(feedback, f'{path}.feedback.{j}', {'signal':'feedback_signal'})
        for j, memory in enumerate(world.get('memory', [])):
            check_terms(memory, f'{path}.memory.{j}', {})
        check('none' not in world.get('dynamics', []) or len(world['dynamics']) == 1, path,
              'contradiction', 'No transition and positive dynamics are mutually exclusive for this world')

    for i, proxy in enumerate(groups['proxies']):
        path = f'proxies.{i}'
        reviewed('proxies', path)
        check_terms(proxy, path, {'source':'proxy_source','modalities':'modality','rendering':'proxy_rendering'})
        reference(proxy.get('target'), 'models', f'{path}.target')

    seen_conditions = set()
    for i, condition in enumerate(paper.get('conditioning', [])):
        path = f'conditioning.{i}'
        reviewed('conditioning', path)
        check_terms(condition, path, {'signal':'condition_signal','role':'condition_role','stages':'condition_stage'})
        reference(condition['target'], 'models', f'{path}.target')
        proxy = reference(condition.get('proxy'), 'proxies', f'{path}.proxy')
        if proxy and proxy.get('target'):
            check(proxy['target'] == condition['target'], path, 'reference', 'Conditioning and proxy target different models')
        # Injection techniques can differ for the same condition. Identical relations should be stored once.
        keys = {(condition['target'], condition['signal'], condition.get('role'), stage,
                 condition.get('proxy'), condition.get('injection')) for stage in condition['stages']}
        check(not keys & seen_conditions, path, 'duplicate', 'Repeated model/condition/stage relation')
        seen_conditions.update(keys)

    for i, item in enumerate(groups['code_usage']):
        path = f'code_usage.{i}'
        reviewed('code', path)
        check_terms(item, path, {'role':'code_role','stages':'code_stage','origin':'code_origin'})
        for field, kind in [('component','components'),('model','models'),('world','worlds')]:
            reference(item.get(field), kind, f'{path}.{field}')

    for i, stage in enumerate(groups['stages']):
        path = f'training.stages.{i}'
        reviewed('training', path)
        check_terms(stage, path, {'kind':'training_kind','methods':'training_method',
                                  'parameter_updates':'parameter_update','data_disclosure':'data_disclosure'})
        reference(stage['model'], 'models', f'{path}.model')
        uses = set()
        data = stage.get('data', [])
        for j, use in enumerate(data):
            where = f'{path}.data.{j}'
            term(use.get('ratio_basis'), 'ratio_basis', f'{where}.ratio_basis', use)
            dataset = reference(use['dataset'], 'datasets', f'{where}.dataset')
            check((use['dataset'],use.get('subset')) not in uses, where, 'duplicate', 'Repeated training data use in one stage')
            uses.add((use['dataset'],use.get('subset')))
            if dataset and 'subset' in use:
                subset = next((s for s in dataset.get('releases', []) if s['subset'] == use['subset']), None)
                check(subset is not None, f'{where}.subset', 'reference', 'Unknown dataset subset')
            else:
                subset = None
            if dataset:
                purposes = (subset or {}).get('purpose') or dataset.get('purpose', [])
                check('evaluation' not in purposes or 'training' in purposes, where, 'contradiction',
                      'An explicitly evaluation-only dataset or subset cannot serve as a training source')
            if 'sampling_ratio' in use:
                check(isfinite(use['sampling_ratio']), f'{where}.sampling_ratio', 'ratio', 'Sampling ratio must be finite')
        if stage.get('sampling_complete'):
            complete = all('sampling_ratio' in use for use in data)
            check(complete, f'{path}.data', 'ratio', 'A complete sampling distribution requires a ratio for each data source')
            if complete and len({use['ratio_basis'] for use in data}) == 1:
                check(isclose(fsum(use['sampling_ratio'] for use in data), 1.0, abs_tol=1e-6),
                      f'{path}.data', 'ratio', 'Complete sampling distribution with one basis must sum to one')

    seen_evaluations = set()
    for i, evaluation in enumerate(paper.get('evaluations', [])):
        path = f'evaluations.{i}'
        reviewed('evaluations', path)
        check_terms(evaluation, path, {'role':'evaluation_role'})
        for dataset in evaluation.get('datasets', []):
            reference(dataset, 'datasets', f'{path}.datasets')
        context = tuple(evaluation.get(key) for key in ('suite','version','task','split')) + (evaluation['evidence']['source'], evaluation['evidence']['location'])
        check(context not in seen_evaluations, path, 'duplicate', 'Combine comparisons within the same evaluation context')
        seen_evaluations.add(context)
        seen_labels = set()
        for j, comparison in enumerate(evaluation.get('comparisons', [])):
            where = f'{path}.comparisons.{j}'
            check_terms(comparison, where, {'result_source':'comparison_source'})
            label = comparison['label'].casefold().strip()
            ref = comparison.get('reference',{})
            key = (label, ref.get('arxiv'), (ref.get('doi') or '').casefold())
            check(key not in seen_labels, where, 'duplicate', 'Repeated method variant in the same comparison context')
            seen_labels.add(key)

    if 'tasks' in paper:
        reviewed('classification', 'tasks')
        term(paper['tasks'], 'task', 'tasks', {})
    if 'contributions' in paper:
        reviewed('classification', 'contributions')
        kinds_seen = Counter(c['kind'] for c in paper['contributions'])
        check(all(n == 1 for n in kinds_seen.values()), 'contributions', 'duplicate', 'Duplicate contribution kind')
        check(sum(c['primary'] for c in paper['contributions']) == 1, 'contributions', 'contradiction',
              'Mark exactly one primary contribution')
        for i, contribution in enumerate(paper['contributions']):
            check_terms(contribution, f'contributions.{i}', {'kind':'contribution_kind'})
