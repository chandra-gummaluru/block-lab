"""What CSC258's labs add to BlockLab: the computer runs programs in MIPS assembly, written the way MARS takes them
(mips.py), and there are test benches for the chips of Labs 2 to 6 (chip_benches.py) and the program of Lab 7
(program_benches.py). In a world with the story 'wired-to-survive-clues' the labs are something to work out, from
notes, locked cases and goals (clues.py, labs.py).
"""

import chip_benches
import program_benches
from clues import setup_clues
from mips import CPU, AsmError, Program
from blocklab.hardware import Fault


def start(source, devices):
    """A CPU about to run this program, from the label main."""
    try:
        program = Program(source)
    except AsmError as e:
        raise Fault(f'It doesn\'t assemble. {e}')
    if 'main' not in program.labels:
        raise Fault('There\'s no label "main": the computer starts there.')
    return CPU(program, devices)


def setup(api):
    api.language(
        'MIPS assembly',
        start,
        tests={b: label for b, (label, _) in program_benches.BENCHES.items()},
        test=program_benches.run,
    )
    for name, b in chip_benches.BENCHES.items():
        api.bench(name, **b)
    setup_clues(api)
