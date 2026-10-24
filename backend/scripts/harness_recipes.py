"""Offline candidate/evaluation/reviewed-promotion CLI. Never calls providers."""
import argparse
import json
from pathlib import Path

from adaptive_backend.harness.recipes import Recipe, candidates, digest, evaluate, load, promote


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('candidates')
    check = commands.add_parser('evaluate')
    check.add_argument('--recipe', type=Path, required=True)
    check.add_argument('--baseline-trials', type=Path, required=True)
    check.add_argument('--candidate-trials', type=Path, required=True)
    install = commands.add_parser('promote')
    install.add_argument('--report', type=Path, required=True)
    install.add_argument('--destination', type=Path, required=True)
    install.add_argument('--approve-report-sha256', required=True)
    rollback = commands.add_parser('rollback')
    rollback.add_argument('--previous', type=Path, required=True)
    rollback.add_argument('--destination', type=Path, required=True)
    rollback.add_argument('--approve-report-sha256', required=True)
    args = parser.parse_args()
    if args.command == 'candidates':
        result = [{'recipe': item.model_dump(), 'sha256': digest(item.model_dump())} for item in candidates()]
    elif args.command == 'evaluate':
        result = evaluate(Recipe.model_validate_json(args.recipe.read_text()),
            json.loads(args.baseline_trials.read_text()), json.loads(args.candidate_trials.read_text()))
        result = {'report': result, 'report_sha256': digest(result)}
    else:
        if args.command == 'rollback':
            load(args.previous)
            report = json.loads(args.previous.read_text())['report']
        else:
            value = json.loads(args.report.read_text())
            report = value.get('report', value)
        result = promote(report, args.destination, args.approve_report_sha256).model_dump()
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
