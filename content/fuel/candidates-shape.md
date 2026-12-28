# What the tank should be asked for

The owner, 28 Dec 2026: *stop asking the tank for failures and ask it for things that were built and
work.*

The reason is supply, not taste. A subject that failed is a subject with the least photography in the
world: the 2016 Kolkata flyover, the 2019 Mumbai foot overbridge and the 2013 Thane building all died
with zero usable assets after every provider, and 18 of 32 discards in one run died on exactly that
line. A subject that was built and still works is the opposite: Commons is full of Anji Khad, the Atal
Tunnel, Delhi Metro, the Statue of Unity, Signature Bridge, Tehri and Bhakra, and the tank already
carries stated dimensions for them.

So `content/fuel/candidates.json` should mostly hold things that were built and work:

- a structure or system that exists today: bridge, tunnel, dam, barrage, metro, railway, canal,
  aqueduct, airport, port, expressway, lift-irrigation scheme, reservoir, plant
- with a change over time the sources state: before it was built, what it replaced, what it moved
- and a stated dimension or capacity where the article gives one (span, height, length, discharge,
  passengers), because that is what a card can draw honestly

Disasters are still allowed. They are not the default shape, and a disaster should only be proposed
when its article carries a real photograph of the event or the place, not a map and not a related
picture of something else.

`tools/fuel_engine.py` enforces the ordering: a candidate whose subject reads as built-and-working is
tried before one whose subject reads as a failure, and the run log says how many of each it saw. The
ordering is not a filter. A failure subject is still worked when the built ones have been tried.
