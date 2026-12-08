"""Stand-in for Pillow. reportlab imports it when it starts, but Finora never draws images,
so shipping the real (native) Pillow would only make the app bigger and the build more fragile."""

__version__ = "0.0.0"      # some tools only look for this
