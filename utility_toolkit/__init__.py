from . import properties
from . import ops_render
from . import ops_organize
from . import ops_utility
from . import ui


modules = (
    properties,
    ops_render,
    ops_organize,
    ops_utility,
    ui,
)


def register():
    for mod in modules:
        mod.register()


def unregister():
    for mod in reversed(modules):
        mod.unregister()


if __name__ == "__main__":
    register()
