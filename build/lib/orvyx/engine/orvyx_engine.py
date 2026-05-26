import pyglet
import sys

window = pyglet.window.Window(width=400, height=300, caption="Pyglet Preview")

@window.event
def on_draw():
    window.clear()

@window.event
def on_close():
    pyglet.app.exit()

pyglet.app.run()