"""Subject-scoped harness proposals and reviewed Markdown experience library."""
from pathlib import Path
import hashlib
import os
from uuid import uuid4

from .recipes import Recipe, digest, load, promote

LESSONS = {
    'missed_question': 'Answer the current learner question first, then give one focused check.',
    'too_complex': 'Define the canonical subject terms in simple language before combining them.',
    'missing_example': 'Use one worked example grounded in the supplied curriculum, then ask for an independent attempt.',
    'prerequisite_gap': 'Check the prerequisite needed for this step before giving a longer derivation.',
    'source_conflict': 'Explicitly distinguish conflicting supplied sources and follow the course source policy.',
}


def filename(subject_id):
    return hashlib.sha256(subject_id.encode()).hexdigest() + '.json'


def resolve(root, subject_id, baseline):
    if root is None:
        return baseline
    path = Path(root) / filename(subject_id)
    if not path.exists():
        return baseline
    recipe = load(path)
    if recipe.subject_id != subject_id:
        raise ValueError('Reviewed subject harness does not match this task')
    return recipe


def propose(subject_id, issues, baseline=None):
    baseline = baseline or Recipe()
    if baseline.subject_id not in {None, subject_id} or not issues or not set(issues) <= set(LESSONS):
        raise ValueError('Use reviewed issue codes and a matching subject baseline')
    guidance = '\n'.join('- ' + LESSONS[issue] for issue in dict.fromkeys(issues))
    common = {**baseline.model_dump(), 'subject_id': subject_id}
    candidates = [
        {**common, 'recipe_id': 'context-focus', 'recent_exchanges': 4, 'excerpt_chars': 1200},
        {**common, 'recipe_id': 'subject-guidance', 'guidance_markdown': guidance},
        {**common, 'recipe_id': 'composed', 'recent_exchanges': 4, 'excerpt_chars': 1200, 'guidance_markdown': guidance},
    ]
    return [{'status': 'unevaluated_proposal', 'issues': list(dict.fromkeys(issues)),
        'recipe': (recipe := Recipe.model_validate(value)).model_dump(), 'sha256': digest(recipe.model_dump())}
        for value in candidates]


def promote_subject(report, root, approved_report_sha256):
    recipe = Recipe.model_validate(report['recipe'])
    if not recipe.subject_id:
        raise ValueError('A subject library entry requires a subject scope')
    root = Path(root)
    path = root / filename(recipe.subject_id)
    promote(report, path, approved_report_sha256)
    lines = ['# Reviewed educational harness library', '', 'Each entry is scoped to one subject.', '']
    for entry in sorted(root.glob('*.json')):
        item = load(entry)
        lines.extend([f'## {item.subject_id}', f'- Profile: `{item.recipe_id}`',
            f'- Manifest: `{entry.name}`', '- Guidance:', item.guidance_markdown or '(context settings only)', ''])
    temporary = root / ('.INDEX.' + uuid4().hex)
    try:
        temporary.write_text('\n'.join(lines), encoding='utf-8')
        os.replace(temporary, root / 'INDEX.md')
    finally:
        temporary.unlink(missing_ok=True)
    return {'subject_id': recipe.subject_id, 'manifest': str(path), 'recipe_sha256': digest(report['recipe']),
        'report_sha256': approved_report_sha256}
