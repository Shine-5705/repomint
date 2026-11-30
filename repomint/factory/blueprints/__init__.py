from .abbrev import AbbreviationBlueprint
from .aliases import CommandAliasesBlueprint
from .bytesize import ByteSizeBlueprint
from .duration import DurationBlueprint
from .rangestep import RangeStepBlueprint
from .relations import OptionRelationsBlueprint

ALL = [
    DurationBlueprint,
    ByteSizeBlueprint,
    RangeStepBlueprint,
    OptionRelationsBlueprint,
    CommandAliasesBlueprint,
    AbbreviationBlueprint,
]
