import argparse
import json
from pathlib import Path

from .schemas import Brief


def main():
    parser = argparse.ArgumentParser(description='Run the offline scripted CrewAI demonstration')
    parser.add_argument('--brief', default='examples/brief.json')
    parser.add_argument('--output', default='data/demo-plan.json')
    args = parser.parse_args()
    from .crew import run_crew
    brief = Brief.model_validate_json(Path(args.brief).read_text())
    plan = run_crew(brief, mode='demo')
    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps({'mode': 'demo', 'plan': plan.model_dump()}, indent=2))
    print(f'Scripted demo saved to {destination}')


if __name__ == '__main__':
    main()
