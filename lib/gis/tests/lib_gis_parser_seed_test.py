# SPDX-FileCopyrightText: 2026 GRASS Development Team
# SPDX-License-Identifier: GPL-2.0-or-later
"""Test the check of the seed option by the parser

An answer of the standard option G_OPT_M_SEED is not checked as an integer
(check_int()) but as a seed, which accepts a wider range and has its own
message. That other integer options stay strict, also one with the key seed,
is tested in lib_gis_parser_integer_test.py. The tests run a Python script,
which has the option read by g.parser, in a session.
"""

import subprocess
import sys

import pytest

SCRIPT = """\
#!/usr/bin/env python3

# %module
# % description: Print the seed
# %end
# %option G_OPT_M_SEED
# %end

import grass.script as gs

if __name__ == "__main__":
    options, flags = gs.parser()
    print(options["seed"])
"""

# A script has no seed function of its own, so the parser must refuse what is
# no seed.
NOT_SEEDS = ["abc", "12abc", "4294967296", "-2147483649"]
SEEDS = ["-2147483648", "0", "2147483648", "4294967295"]


@pytest.fixture
def run(xy_session_for_module, tmp_path):
    """Run the script with the arguments and return the finished process"""
    script = tmp_path / "seed_option.py"
    script.write_text(SCRIPT)

    def run_script(*arguments):
        return subprocess.run(
            [sys.executable, str(script), *arguments],
            env=xy_session_for_module.env,
            capture_output=True,
            text=True,
            check=False,
        )

    return run_script


@pytest.mark.parametrize("value", NOT_SEEDS)
def test_the_seed_option_refuses_what_is_no_seed(run, value):
    result = run(f"seed={value}")

    assert result.returncode != 0
    assert f"Invalid random seed <{value}>" in result.stderr


@pytest.mark.parametrize("value", SEEDS)
def test_the_seed_option_accepts_the_range_of_seeds(run, value):
    # The negative test for the one above: this is what the parser lets
    # through, so the refusals could not come from a blanket rejection. The
    # value 2147483648 is refused by check_int() for any other option.
    result = run(f"seed={value}")

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == value
