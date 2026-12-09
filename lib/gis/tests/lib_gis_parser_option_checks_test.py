"""Test the checks of the parser which do not depend on the type of an option

Required options, the list of values of an option, the number of values of an
option with a key_desc, the rules between options and flags, and unknown
options and flags are checked by the parser in libgis for every tool. The
tests of the tools rely on these checks and do not repeat them. The tests run
a Python script, which has the options read by g.parser, in a session.
"""

import subprocess
import sys

import pytest

SCRIPT = """\
#!/usr/bin/env python3

# %module
# % description: Print the options and flags
# %end
# %option
# % key: input
# % description: A required option
# % type: string
# % required: yes
# %end
# %option
# % key: method
# % description: One value of a list
# % type: string
# % options: average,median,minimum
# % required: no
# %end
# %option
# % key: methods
# % description: Several values of a list
# % type: string
# % options: average,median,minimum
# % multiple: yes
# % required: no
# %end
# %option
# % key: coordinates
# % description: Pairs of coordinates
# % type: double
# % key_desc: east,north
# % multiple: yes
# % required: no
# %end
# %option
# % key: percentile
# % description: An option which needs the flag e
# % type: double
# % required: no
# %end
# %option
# % key: color
# % description: One of two exclusive options
# % type: string
# % required: no
# %end
# %option
# % key: raster
# % description: The other of two exclusive options
# % type: string
# % required: no
# %end
# %flag
# % key: e
# % description: Allow percentile
# %end
# %flag
# % key: p
# % description: Print, not with c
# %end
# %flag
# % key: c
# % description: Check, not with p
# %end
# %rules
# % requires: percentile,-e
# % exclusive: -p,-c
# % exclusive: color,raster
# % required: color,raster
# %end

import grass.script as gs

if __name__ == "__main__":
    options, flags = gs.parser()
    print(
        "|".join(
            [
                options["input"],
                options["method"],
                options["methods"],
                options["coordinates"],
                options["percentile"],
                options["color"] or options["raster"],
                "".join(sorted(key for key, value in flags.items() if value)),
            ]
        )
    )
"""

# Arguments with which the script runs: the required input and one of the
# options of which at least one is required.
VALID = ("input=a", "color=grey")


@pytest.fixture
def run(xy_session_for_module, tmp_path):
    """Run the script with the arguments and return the finished process"""
    script = tmp_path / "option_checks.py"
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


def test_valid_arguments_are_accepted(run):
    result = run(*VALID)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "a|||||grey|"


def test_a_missing_required_option_is_refused(run):
    # Another option is given, so that the parser does not print the usage, as
    # it does without arguments when stdin is a terminal.
    result = run("color=grey")

    assert result.returncode != 0
    assert "Required parameter <input> not set" in result.stderr


@pytest.mark.parametrize("value", ["average", "median", "minimum"])
def test_a_value_of_the_list_is_accepted(run, value):
    result = run(*VALID, f"method={value}")

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().split("|")[1] == value


def test_a_unique_beginning_of_a_value_of_the_list_is_completed(run):
    result = run(*VALID, "method=med")

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().split("|")[1] == "median"


# A value of only spaces is refused as well: t.connect relies on that for the
# driver, whose variable libgis would otherwise remove.
@pytest.mark.parametrize("value", ["mean", "averages", "AVERAGE", "   "])
def test_a_value_outside_the_list_is_refused(run, value):
    result = run(*VALID, f"method={value}")

    assert result.returncode != 0
    assert f"Value <{value}> out of range for parameter <method>" in result.stderr


def test_each_of_several_values_is_checked_against_the_list(run):
    accepted = run(*VALID, "methods=average,minimum")
    refused = run(*VALID, "methods=average,mean")

    assert accepted.returncode == 0, accepted.stderr
    assert accepted.stdout.strip().split("|")[2] == "average,minimum"
    assert refused.returncode != 0
    assert "Value <mean> out of range for parameter <methods>" in refused.stderr


def test_values_in_multiples_of_the_key_desc_are_accepted(run):
    result = run(*VALID, "coordinates=1,2,3,4")

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().split("|")[3] == "1,2,3,4"


def test_values_which_are_no_multiple_of_the_key_desc_are_refused(run):
    result = run(*VALID, "coordinates=1,2,3")

    assert result.returncode != 0
    assert "Option <coordinates> must be provided in multiples of 2" in result.stderr


def test_an_option_which_requires_a_flag_is_accepted_with_it(run):
    result = run(*VALID, "percentile=10", "-e")

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().split("|")[4] == "10"


def test_an_option_which_requires_a_flag_is_refused_without_it(run):
    result = run(*VALID, "percentile=10")

    assert result.returncode != 0
    assert "Option <percentile> requires <-e>" in result.stderr


@pytest.mark.parametrize("flags", ["-p", "-c"])
def test_one_of_two_exclusive_flags_is_accepted(run, flags):
    result = run(*VALID, flags)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().split("|")[6] == flags[1]


def test_two_exclusive_flags_are_refused(run):
    result = run(*VALID, "-pc")

    assert result.returncode != 0
    assert "Options <-p> and <-c> are mutually exclusive" in result.stderr


def test_two_exclusive_options_are_refused(run):
    result = run("input=a", "color=grey", "raster=elevation")

    assert result.returncode != 0
    assert "Options <color> and <raster> are mutually exclusive" in result.stderr


def test_one_of_the_options_of_which_one_is_required_must_be_given(run):
    result = run("input=a")

    assert result.returncode != 0
    assert (
        "At least one of the following options is required: <color> and <raster>"
        in result.stderr
    )


def test_an_unknown_flag_is_refused(run):
    result = run(*VALID, "-t")

    assert result.returncode != 0
    assert "Sorry, <t> is not a valid flag" in result.stderr


def test_an_unknown_option_is_refused(run):
    result = run(*VALID, "directory=out")

    assert result.returncode != 0
    assert "Sorry, <directory> is not a valid parameter" in result.stderr
