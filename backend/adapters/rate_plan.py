"""Rate plan selection: single-click mount. The shell takes four boxes built from the init params."""
import validate_params

HAS_IDS = True


def run_checks(params):
    return validate_params.run_checks(params)


def boxes(params):
    return validate_params.build_boxes(params)


def mount_input(params):
    return boxes(params)
