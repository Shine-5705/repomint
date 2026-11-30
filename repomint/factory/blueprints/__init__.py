from .abbrev import AbbreviationBlueprint
from .aliases import CommandAliasesBlueprint
from .bytesize import ByteSizeBlueprint
from .choicealias import ChoiceAliasBlueprint
from .duration import DurationBlueprint
from .keyvalue import KeyValueBlueprint
from .rangestep import RangeStepBlueprint
from .relations import OptionRelationsBlueprint
from .sections import SectionsBlueprint

ALL = [
    DurationBlueprint,
    ByteSizeBlueprint,
    KeyValueBlueprint,
    RangeStepBlueprint,
    ChoiceAliasBlueprint,
    OptionRelationsBlueprint,
    CommandAliasesBlueprint,
    AbbreviationBlueprint,
    SectionsBlueprint,
]
