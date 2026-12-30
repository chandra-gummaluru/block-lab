"""Assembly language for the computer: programs in MIPS, the way MARS writes them (mips.py), and benches that test the
subroutines of Lab 7 (benches.py). The computer itself, its disks, screen, keyboard and radio are part of BlockLab.
"""

import benches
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
        'MIPS assembly', start, tests={b: label for b, (label, _) in benches.BENCHES.items()}, test=benches.run
    )
