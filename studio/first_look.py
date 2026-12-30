import sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
import core
core.reset(); n = core.load_model("tabernacle", only={"tab.ark"}); print(len(n), core.bounds(n)); core.neutral_light()
core.camera((-3, 3.4, -20.9), (0, 1.45, -25)); core.render(core.SHOTS / "first.png", 600, 400, 16)
