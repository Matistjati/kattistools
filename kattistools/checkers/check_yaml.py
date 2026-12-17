from pathlib import Path
import yaml

from kattistools.checkers.checker import Checker
from kattistools.common import edit_distance
from kattistools.args import Args
import re

class ProblemYamlChecker(Checker):
    def __init__(self, path: Path, args: Args):
        super().__init__("problem.yaml", path, args)
        self.handle_problem(path)

    def any_begins_case_insensitive(self, lines, needle):
        return any(line.lower().startswith(needle.lower()) for line in lines)

    def get_contest_source(self, path: Path):
        competitions = {}
        competitions["skolkval"]="skolkval"
        competitions["skol"]="skolkval"
        competitions["onlinekval"]="onlinekval"
        competitions["online"]="onlinekval"
        competitions["katt"]="KATT"
        competitions["katt1"]="KATT"
        competitions["katt2"]="KATT"
        competitions["katt3"]="KATT"
        competitions["district"] = "distriktsmästerskap"
        competitions["lager"]="lägertävling"
        competitions["final"]="final"
        competitions["langtavling"]="långtävling"
        competitions["unused"] = ""

        for c, realc in competitions.items():
            if c in path.resolve().parts:
                return realc
        self.print_error(f"can't find competition type for \"{path.resolve().parts[-2]}\"")
        return None

    def get_contest_year(self, path: Path):
        for part in path.resolve().parts:
            if part.startswith("swedish-olympiad-"):
                return part.split("swedish-olympiad-")[1]
        self.print_error(f"Couldn't determine contest year for \"{path.resolve().parts[-2]}\"")
        return None

    def check_source_PO(self, lines, path: Path):
        is_po = any("swedish-olympiad" in part for part in path.resolve().parts)
        # We only know the source "should be" for PO
        if not is_po:
            return
        for line in filter(lambda line: line.startswith("source:"), lines):
            source = self.get_contest_source(path)
            if not source:
                return
            year = self.get_contest_year(path)
            if not year:
                return
            
            desired_source = f"Programmeringsolympiadens {source} {year}"
            yaml_source = line.split("source:")[1].strip()
            # Sometimes, there's a comment of where it's really from
            if "#" in yaml_source:
                yaml_source = yaml_source.split("#")[0].strip()
            if yaml_source != desired_source:
                self.print_error(f"source is '{yaml_source}', want '{desired_source}'")

    def check_source_ioi_like(self, yaml, path: Path):
        known_olympiads = ["IOI", "CEOI", "BOI", "EGOI"]
        exclusions = [name.lower() for name in ["EGOI-qual"]]
        if any(olympiad_name.lower() in part.lower() for part in path.resolve().parts for olympiad_name in known_olympiads) \
            and not any(exclusion.lower() in part.lower() for part in path.resolve().parts for exclusion in exclusions):
            desired_source = r"^[A-Z][a-zA-Z']*( [a-zA-Z']+)* \([A-Z]+\) \d{4}, (Day \d|Practice Contest)$"
            source = yaml.get("source", "")
            if re.match(desired_source, source) is None:
                self.print_error(f'source is "{source}", want something like "European Girls\' Olympiad in Informatics (EGOI) 2023, Day 1"')


    def check_rights_owner(self, yaml):
        # If there is no owner, we should change it to PO
        if 'rights_owner' in yaml:
            desired_rights_owner = 'Programmeringsolympiaden'
            yaml_rights_owner = yaml['rights_owner']
            if desired_rights_owner != yaml_rights_owner and edit_distance(desired_rights_owner, yaml_rights_owner) <= 3:
                self.print_error(f"Likely typo: rights_owner is {yaml_rights_owner}, not {desired_rights_owner}")
        else:
            self.print_warning_if("No rights_owner given: should be \"rights_owner: Programmeringsolympiaden\"",
                                  [self.is_po_problem])

    def check_license(self, yaml):
        desired_license = 'cc by-sa'
        if 'license' not in yaml:
            self.print_error(f"No license given: should be \"license: {desired_license}\"")
            return
        yaml_license = str(yaml['license']).strip()
        if yaml_license.lower() == 'unknown':
            self.print_error(f"license is 'unknown': should be \"license: {desired_license}\"")
        elif yaml_license.lower() != desired_license:
            self.print_warning(f"license is '{yaml_license}', normally it should be '{desired_license}'")

    def handle_problem(self, path):
        # We can assume that problem.yaml exists, since that is precondition to be considred a problem
        lines = []
        with open(path / "problem.yaml", "r") as f:
            lines = list(map(lambda line: line.strip(), f.readlines()))
        with open(path / "problem.yaml", "r") as f:
            problem_yaml = yaml.safe_load(f)
            if not problem_yaml:
                problem_yaml = {}

        self.check_source_PO(lines, path)
        self.check_source_ioi_like(problem_yaml, path)
        self.check_rights_owner(problem_yaml)
        self.check_license(problem_yaml)

        # Forbid name until the new problem format
        forbidden_keys = ["on_reject", "range", "objective"]
        for key in forbidden_keys:
            if key in problem_yaml:
                self.print_error(f"problem.yaml should not have field {key}")


        disallowed_author_special_chars = [
            '/', '\\', '<', '>', '$', '"', "'",
            '?', '*', '|', ':', ';', '@', '#', '!'
        ]
        if 'author' in problem_yaml and problem_yaml['author']:
            author_name = problem_yaml['author']
            if author_name.lower() == 'programmeringsolympiaden':
                self.print_error("Having programmeringsolympiaden as author is bad practice (problem.yaml)")
            for char in disallowed_author_special_chars:
                if char in author_name:
                    self.print_error(f"Problem author should not contain special character {char}")
            if '&' in author_name:
                self.print_error('Use comma to separate author names, not &')
        else:
            self.print_warning('\'problem.yaml\' has no author')

        is_scoring = False
        if 'type' in problem_yaml:
            if 'scoring' in problem_yaml['type']:
                is_scoring=True
        
        if is_scoring:
            has_test_data_groups = False
            if 'grading' in problem_yaml:
                for key in problem_yaml['grading']:
                    if key == 'show_test_data_groups':
                        if problem_yaml['grading'][key] == True:
                            has_test_data_groups = True
                    elif key == 'objective':
                        objective = problem_yaml['grading'][key]
                        if objective == 'max':
                            self.print_warning("Do not specify 'grading: objective: max' in problem.yaml; it is the default")
                        elif objective == 'min':
                            self.print_error("Never use minimization problems; Kattis does not support minimization")
                    else:
                        self.print_error(f"Unknown key '{key}' under grading in problem.yaml")

            if not has_test_data_groups:
                self.print_error("Missing 'grading: show_test_data_groups: true' in problem.yaml")


        if not is_scoring:
            self.print_error_if("problem.yaml must have 'type: scoring'",
                             [self.is_po_problem])

        if 'validation' in problem_yaml and 'default' in problem_yaml['validation'].split():
            self.print_warning("problem.yaml contains 'validation: default', which does nothing. Remove.")
