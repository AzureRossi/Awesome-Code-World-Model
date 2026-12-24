import * as query from './query.js';
import { esc } from './dom.js';
export function createFieldControls({ searchUI, topicTree, papers, topicsById, vocabularies }) {
  const filterDefinitions = query.filterDefinitions(vocabularies, papers, topicTree);
  const facetDefinitions = new Map(
    filterDefinitions
      .filter((field) => field.path && !['search_text', 'author_text'].includes(field.path))
      .map((field) => [field.path, field]),
  );
  const facetOptionValue = (field, value) =>
    JSON.stringify(
      field.type === 'boolean'
        ? { yes: true, no: false, unknown: null }[value]
        : ['integer', 'number'].includes(field.type)
          ? Number(value)
          : value,
    );
  const facetFieldLabel = (field) =>
    /^(technical_details|dataset_scales|dataset_releases|training_data_uses|evaluation_comparisons|world_observability|world_persistence|world_feedback|training_model_updates)\./.test(
      field.path,
    )
      ? field.path
      : field.label;
  function facetCaption(field, value) {
    if (value === 'missing') return 'Not recorded';
    if (value === 'exists') return 'Recorded';
    const raw = JSON.parse(value);
    if (raw === null) return 'Unknown';
    if (typeof raw === 'boolean') return raw ? 'Yes' : 'No';
    if (field.path === 'taxonomy') return topicsById.get(raw)?.title || String(raw);
    return field.options?.find((option) => facetOptionValue(field, option.value) === value)?.label || String(raw);
  }

  // Familiar labels for common controls. Technical controls are generated
  // from the field catalog, including single-binding derived collections.
  const browseFields = {
    'code.linked': ['Code', 'The paper links to code.'],
    'data.linked': ['Data link', 'The paper links to a dataset or data download.'],
    'weights.linked': ['Weights', 'The paper links to model weights.'],
    public_data: ['Public dataset', 'At least one dataset in the paper is publicly accessible.'],
    domains: ['Domains', 'Where the work applies, such as robotics, games or video generation.'],
    'track.primary': [
      'Primary track',
      'The main contribution of the paper, such as a method, dataset or benchmark.',
    ],
    year: ['Year', 'The year the work first became public.'],
    published: ['First public date', 'First public release, including preprints.'],
    tasks: ['Tasks', 'Tasks such as scene reconstruction or video generation.'],
    taxonomy_nodes: ['Research topics', 'Papers in the selected topic or any of its subtopics.'],
    reported_code_roles: [
      'Code roles',
      'What the code does, such as building a scene, updating state or checking a result.',
    ],
    'technical_details.world_representation.representations': [
      'World representation',
      'How the work describes a world, for example as a scene program or explicit state and rules.',
    ],
    'technical_details.world_representation.dynamics': [
      'Dynamics',
      'How the world changes over time, for example through rules, physics or a learned model.',
    ],
    'technical_details.interaction': [
      'Interaction',
      'How a user or agent can change the world during generation or playback.',
    ],
    'technical_details.refinement_signals': [
      'Refinement signals',
      'What guides revisions to the program, such as execution results or visual feedback.',
    ],
    'technical_details.evaluation_targets': [
      'Evaluation targets',
      'What the experiments measure, such as visual fidelity, latency or task success.',
    ],
    delivery: [
      'Delivery',
      'How a model delivers output, such as streaming frames or expanding a world on demand.',
    ],
    'github.stars': [
      'GitHub stars',
      'Stars on the highest-starred official repository, or an eligible associated repository when no official count is available.',
    ],
    'huggingface.upvotes': [
      'Hugging Face upvotes',
      'Votes on the Hugging Face paper page at the latest recorded check.',
    ],
    'verification.basis': [
      'Source reviewed',
      'The source used to check the paper record, such as the abstract or full text.',
    ],
  };
  const tagHelp = {
    'technical_details.world_states.scope': 'Which scene, task or part of the system this state describes.',
    'technical_details.world_states.stochasticity': 'Whether the same initial state and actions can produce different outcomes.',
    'technical_details.datasets.scale.scope': 'Which subset or conditions the reported quantity covers.',
    'technical_details.models.generates': 'What the model produces, such as video or depth maps.',
    'technical_details.benchmarks.outputs': 'What the benchmark expects a system to produce.',
    'technical_details.datasets.modalities': 'What the dataset contains, such as images or text.',
    'technical_details.proxies.modalities':
      'What the intermediate representation contains, such as depth or motion.',
    'track.secondary': 'Other contributions of the paper beyond its primary track.',
    'track.any': 'The primary track and any additional tracks assigned to the paper.',
    base_models: 'The pretrained models that the authors build on.',
    'code.released': 'Whether the authors released code for a component of the work.',
    'weights.released': 'Whether the authors released trained model weights.',
    'technical_details.datasets.access': 'Who can obtain the dataset itself.',
    'technical_details.datasets.purpose':
      'Intended use of the dataset. Training stages list the data actually used.',
    'technical_details.training.stages.methods': 'How the model is trained at a particular stage.',
    'technical_details.evaluations.role': 'Whether the paper proposes a protocol or runs it in experiments.',
    'technical_details.world_states.interaction': 'How actions or edits affect this particular world state.',
    'technical_details.models.delivery': 'How this model makes its output available during generation.',
    'technical_details.video_generation.configurations.delivery': 'How video is delivered in this configuration.',
    'technical_details.training.stages.data_accesses': 'Who can obtain the data used in this training stage.',
    'components.release.plan': 'What the authors plan to release for this component.',
    'dataset_releases.plan': 'What the authors plan to release for this dataset.',
  };
  const vocabularyHelp = {
    reconstruction_method: 'How observations are turned into a world model.',
    proxy_source: 'Where the intermediate scene or control input comes from.',
    condition_role: 'What the input controls in the generated output.',
    condition_timing: 'When the control signal is produced relative to the consuming run.',
    injection_method: 'How the model incorporates a control signal.',
    code_role: 'What this piece of code does in the system.',
    code_stage: 'When the system uses code.',
    code_origin: 'Who wrote or generated the code.',
    agent_strategy: 'How the agent builds or revises the world.',
    feedback_signal: 'What the system observes to guide its next step.',
    training_status: 'Whether the authors trained or adapted a model.',
    training_kind: 'The type of training performed at this stage.',
    component_kind: 'Which part of the system the release covers.',
    dataset_access: 'Who can obtain the dataset.',
    dataset_purpose: 'How the authors use the dataset.',
    scale_unit: 'What the dataset size counts, such as frames or episodes.',
    scale_qualifier: 'Whether the reported size is exact, approximate or a bound.',
    ratio_basis: 'What the data proportion is measured against.',
    training_method: 'How the model learns from this data.',
    stochasticity: 'Whether repeating the same steps can produce different states.',
    modality: 'What form the observations take, such as images or depth maps.',
    video_paradigm: 'The generation method used by the video model.',
    parameter_update: 'Which model parameters change during training.',
    observer: 'The component that reads the world state.',
    evaluation_stage: 'Which part of the system the benchmark tests.',
    condition_signal: 'The input that guides generation, such as depth or motion.',
    proxy_rendering: 'How the intermediate scene is rendered.',
    release_coverage: 'How much of the original material has been released.',
    release_access: 'Who can access the released material.',
  };
  function explanation(path) {
    const field = vocabularies.fields[path];
    return browseFields[path]?.[1] || tagHelp[path] || field?.description || vocabularyHelp[field?.vocabulary];
  }
  function fieldHelp(path) {
    const field = vocabularies.fields[path];
    const description = explanation(path);
    if (description) return description;
    const examples = Object.values(vocabularies.vocabularies?.[field?.vocabulary]?.values || {}).slice(0, 3);
    return examples.length ? examples.join(' · ') : field?.label || path;
  }
  const infoButton = (path, title, example = path) =>
    `<button type="button" class="field-info" data-example="${esc(example)}" data-info="${esc(path)}" aria-label="About ${esc(title)}"><svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><circle cx="10" cy="10" r="8" stroke="currentColor" fill="none" stroke-width="1.5"/><path stroke="currentColor" stroke-width="1.8" stroke-linecap="round" d="M10 9v5M10 6v.2"/></svg></button>`;
  function bindFieldHelp(dialog) {
    const tip = document.createElement('div');
    tip.className = 'field-tip';
    tip.id = dialog.id + '-help';
    tip.setAttribute('role', 'tooltip');
    tip.hidden = true;
    const inPage = !dialog.matches('dialog');
    (inPage ? document.body : dialog).append(tip);
    let active = null,
      pinned = false,
      timer;
    function hide() {
      clearTimeout(timer);
      active?.removeAttribute('aria-describedby');
      active = null;
      pinned = false;
      tip.hidden = true;
    }
    function show(anchor, pin = false) {
      hide();
      active = anchor.control || anchor;
      pinned = pin;
      const path = anchor.dataset.info;
      tip.textContent = anchor.getAttribute('aria-description') || fieldHelp(path);
      if (anchor.dataset.example) {
        const code = document.createElement('code');
        code.textContent = anchor.dataset.example;
        tip.append(code);
      }
      tip.hidden = false;
      active.setAttribute('aria-describedby', tip.id);
      const box = anchor.getBoundingClientRect(),
        bounds = inPage ? { left: 0, top: 0, right: innerWidth, bottom: innerHeight } : dialog.getBoundingClientRect();
      const left = Math.min(box.left, bounds.right - tip.offsetWidth - 10);
      const top =
        box.bottom + tip.offsetHeight + 10 < bounds.bottom ? box.bottom + 5 : box.top - tip.offsetHeight - 5;
      tip.style.left = Math.max(bounds.left + 10, left) + 'px';
      tip.style.top = Math.max(bounds.top + 6, top) + 'px';
    }
    dialog.addEventListener('pointerover', (event) => {
      const anchor = event.target.closest('[data-info]');
      if (!anchor || event.pointerType === 'touch' || pinned || anchor.contains(event.relatedTarget)) return;
      clearTimeout(timer);
      timer = setTimeout(() => {
        if (anchor.matches(':hover')) show(anchor);
      }, anchor.matches('.term-help') ? 480 : 250);
    });
    dialog.addEventListener('pointerout', (event) => {
      const anchor = event.target.closest('[data-info]');
      if (pinned || (!anchor && event.target !== tip) || anchor?.contains(event.relatedTarget)) return;
      clearTimeout(timer);
      timer = setTimeout(hide, 140);
    });
    tip.onpointerenter = () => clearTimeout(timer);
    tip.onpointerleave = () => {
      if (!pinned) hide();
    };
    dialog.addEventListener('focusin', (event) => {
      const anchor = event.target.closest('[data-info]');
      if (anchor && event.target.matches(':focus-visible')) show(anchor);
      else if (!anchor) hide();
    });
    dialog.addEventListener('click', (event) => {
      const button = event.target.closest('button.field-info, .term-help');
      if (button && !(active === button && pinned)) show(button, true);
      else if (!tip.contains(event.target)) hide();
    });
    dialog.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && !tip.hidden) {
        event.preventDefault();
        hide();
      }
    });
    dialog.addEventListener('focusout', (event) => {
      if (event.target === active && active.matches('.term-help')) hide();
    });
    // Scrolling a cell into view can finish just after pointerover.
    function onScroll() {
      if (active) hide();
    }
    if (inPage) window.addEventListener('scroll', onScroll);
    dialog.addEventListener('scroll', onScroll, true);
    dialog.addEventListener('close', hide);
    window.addEventListener('resize', hide);
  }
  // Search the same field names and paths in both panels, including display shortcuts.
  const fieldTitles = new Map();

  for (const field of Object.values(searchUI.displayFields)) {
    if (field.path) fieldTitles.set(field.path, field.title);
  }
  function matchesField(needle, path, label, group) {
    const text = [
      path,
      searchUI.sourcePath(path),
      label,
      group,
      fieldTitles.get(path),
      browseFields[path]?.[0],
      vocabularies.fields[path]?.label,
    ]
      .join(' ')
      .toLowerCase()
      .replaceAll('_', ' ');
    return needle
      .replaceAll('_', ' ')
      .split(/\s+/)
      .every((word) => text.includes(word));
  }
  function categoryButtons(groups, current, kind) {
    const technical = searchUI.technicalGroups(vocabularies.fields);
    let started = false;
    return [...groups]
      .map(([id, entry]) => {
        const nested = technical.includes(id);
        const section = nested && !started ? '<strong class="facet-section">Technical Details</strong>' : '';
        if (nested) started = true;
        return (
          section +
          `<button type="button" class="facet-nav${nested ? ' facet-subgroup' : ''}" data-${kind}-category="${esc(id)}" aria-pressed="${id === current}">${esc(entry.label)}<span class="nav-count" aria-hidden="true"></span></button>`
        );
      })
      .join('');
  }

  return {
    filterDefinitions,
    facetDefinitions,
    facetOptionValue,
    facetFieldLabel,
    facetCaption,
    browseFields,
    bindFieldHelp,
    explanation,
    infoButton,
    matchesField,
    categoryButtons,
  };
}
