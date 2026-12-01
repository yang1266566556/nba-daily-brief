"""Unattended daily NBA recap.

The public pipeline reads ESPN's site JSON, writes one Chinese brief, and
renders figures with the vendored academic ggplot helpers. It does not invent
scores, quotes, or injuries when a source is missing.
"""

__version__ = "0.1.0"
