"""The engine changes this pipeline made must survive a fold-back from the producer.

The fuel engine is written elsewhere and arrives as a tarball. Twice on 24 Dec 2026 a tarball cut from
a copy that predated the pipeline's change reverted it silently - the used-list went back to recording
only that a slug was spent, not why, which is exactly the state the owner asked to end. A comment does
not stop that. This does: it fails, and the fuel-daily workflow runs it before the engine.

  python3 tools/fuel_engine_selftest.py
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fuel_engine as E

fails = []


def check(name, ok, detail=""):
    print("%-58s %s%s" % (name, "ok" if ok else "FAIL", ("  " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


# 1. mark_used takes a reason and records it
tmp = tempfile.mkdtemp(prefix="fuel-selftest-")
saved = E.CANDIDATES_USED
E.CANDIDATES_USED = os.path.join(tmp, "candidates-used.json")
try:
    E.mark_used(tmp, ["a-slug"], {"a-slug": "rejected: no sourced cause"})
    E.mark_used(tmp, ["b-slug"], {"b-slug": "written: a seed"})
    got = json.load(open(E.CANDIDATES_USED, encoding="utf-8"))
    check("mark_used records a slug", got.get("slugs") == ["a-slug", "b-slug"], str(got.get("slugs")))
    why = got.get("why") or {}
    check("mark_used records why a slug was spent",
          (why.get("a-slug") or {}).get("reason") == "rejected: no sourced cause", str(why.get("a-slug")))
    check("mark_used records a written seed differently",
          (why.get("b-slug") or {}).get("reason") == "written: a seed", str(why.get("b-slug")))
    check("mark_used dates the reason", bool((why.get("a-slug") or {}).get("at")))
    # calling it again must not duplicate a slug
    E.mark_used(tmp, ["a-slug"], {"a-slug": "rejected: no sourced cause"})
    again = json.load(open(E.CANDIDATES_USED, encoding="utf-8"))
    check("mark_used is idempotent", again.get("slugs") == ["a-slug", "b-slug"], str(again.get("slugs")))
finally:
    E.CANDIDATES_USED = saved

# 2. the arc rules the owner set must be in the engine at all
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fuel_engine.py"), encoding="utf-8").read()
check("the engine has a warning-ignored shape", "warning" in src.lower())

# 3. a cause has to be able to produce the consequence (26 Dec 2026)
#
# anchored() only asked whether two sentences share a word, so a plant opening date explained the gas
# that killed 2,500 people: both sentences say "plant". The old assembly accepted the arc below; the
# new one refuses it. That is the check this file exists for: if a fold-back from the producer removes
# it, this fails and fuel-daily stops before writing a seed built on a sentence that explains nothing.


def fact(claim, year, cause=False, cons=None, toll=0, corr=True):
    return {"claim": claim, "year": year, "cause": cause, "consequence": cons, "toll": toll,
            "corroborated": corr, "extent": "", "year_derived": False,
            "src1_url": "https://a.invalid/1", "src1_publisher": "A",
            "src2_url": "https://b.invalid/2", "src2_publisher": "B"}


opening = [
    fact("The Bhopal plant began production of methyl isocyanate in 1980.", 1980, cause=True),
    fact("Water entered a tank at the Bhopal plant, and the gas that escaped killed about 2,500 "
         "people in Bhopal.", 1984, cause=True, cons=("lives lost", "2500", 5), toll=2500),
    fact("The plant's tank was designed to hold methyl isocyanate under pressure.", 1970),
]
try:
    bad = E.arc(opening, subject="Bhopal disaster")
    check("an opening date is refused as the cause of the disaster", False,
          "assembled cause: " + bad["cause"]["claim"])
except E.Discard as d:
    check("an opening date is refused as the cause of the disaster",
          "no plausible cause" in str(d), str(d))

physical = [
    fact("Water entered a tank holding methyl isocyanate at the Bhopal plant on the night of "
         "2 December 1984.", 1984, cause=True),
    fact("The gas that escaped from the Bhopal plant killed about 2,500 people and affected 500,000.",
         1984, cause=True, cons=("lives lost", "2500", 5), toll=2500),
    fact("The plant's tank was designed to hold methyl isocyanate under pressure.", 1970),
]
try:
    good = E.arc(physical, subject="Bhopal disaster")
    check("a physical act before the consequence still assembles an arc",
          good["cause"]["year"] == 1984 and good["before"]["year"] == 1970,
          str(good["cause"]["year"]) + "/" + str(good["before"]["year"]))
except E.Discard as d:
    check("a physical act before the consequence still assembles an arc", False, str(d))

# 4. a stated-scale displacement is a changed place (the Radcliffe line, 26 Dec 2026)
radcliffe = ("Published on 17 August 1947, two days after independence, the line split Punjab and "
             "Bengal, and over 15 million people migrated across the new borders in the months "
             "around August 1947.")
check("a figure of people driven out counts as a consequence",
      E.FF.consequence(radcliffe) is not None, str(E.FF.consequence(radcliffe)))
check("a migration with no figure behind it still does not",
      E.FF.consequence("Many people migrated across the new borders afterwards.") is None)

# 5. a before-state is how the thing stood, not only the words on a list (Bhopal, 26 Dec 2026)
check("a construction of the thing with no state word is a before-state",
      E.condition_state({"claim": "Union Carbide built the Bhopal plant in 1969.", "year": 1969}))
check("a plain state-of-being sentence is a before-state",
      E.condition_state({"claim": "The Bhopal plant was built in 1969 to make pesticides such as "
                                  "Sevin.", "year": 1969}))
check("an administrative sentence is still not a before-state",
      not E.condition_state({"claim": "The plant was renamed Union Carbide India Limited in 1995.",
                             "year": 1995}))

# 6. a year or an age is not a death toll (Bhopal, 26 Dec 2026)
check("a year is not a toll",
      E.FF.toll_count("Warren Anderson, then 92 years old, died in 2014.") == 0,
      str(E.FF.toll_count("Warren Anderson, then 92 years old, died in 2014.")))
check("a real toll still counts",
      E.FF.toll_count("The gas killed about 2,500 people in the first days.") == 2500,
      str(E.FF.toll_count("The gas killed about 2,500 people in the first days.")))

# 7. a toll sentence with no date of its own joins the event it belongs to (Bhopal, 26 Dec 2026)
_undated = [
    fact("During the late evening hours of 2 December 1984, water entered tank E610 at the Bhopal "
         "plant.", 1984, cause=True),
    fact("The gas that escaped from the Bhopal plant killed about 2,500 people in the first days.",
         None, cons=("lives lost", "2500", 5), toll=2500),
    fact("At the time of the failure the Bhopal plant tank E610 contained 42 tons of liquid MIC.", 1984),
]
E.attach_undated_consequences(_undated, subject="Bhopal disaster")
check("an undated toll sentence takes the year of the event it shares words with",
      _undated[1]["year"] == 1984 and _undated[1].get("year_derived") is True,
      str(_undated[1]["year"]))
_far = [fact("A dam in another country collapsed in 1902.", 1902),
        fact("The gas that escaped from the Bhopal plant killed about 2,500 people in the first days.",
             None, cons=("lives lost", "2500", 5), toll=2500)]
E.attach_undated_consequences(_far, subject="Bhopal disaster")
check("an undated toll is not moved onto an unrelated incident",
      _far[1]["year"] is None, str(_far[1]["year"]))

check("a toll with a year in the same sentence still counts",
      E.FF.toll_count("More than 3,000 people died in the weeks after the leak in 1984.") == 3000,
      str(E.FF.toll_count("More than 3,000 people died in the weeks after the leak in 1984.")))

# The shelf was built for the story shape and not for the channel: it filled with Flixborough and
# the Johnstown Flood. Bharat Unfolded is a channel about India, so the supply has to say which
# subjects are the channel's own. This reads the article, never a model's opinion of it.
_ind = E.FS.india_linked
check("an Indian subject is recognised by its categories",
      _ind({"categories": ["Disasters in India"], "wikitext": ""}) is True)
check("an Indian subject is recognised by its own opening when the categories are thin",
      _ind({"categories": [], "wikitext": "The Morbi suspension bridge in Gujarat, India, "
                                          "collapsed on 30 October 2022."}) is True)
check("a foreign subject is not Indian, however good its shape",
      _ind({"categories": ["Bridges in Canada"],
            "wikitext": "The Quebec Bridge crosses the St. Lawrence River in Canada."}) is False)
check("an empty article is not Indian",
      _ind(None) is False)


print("FUEL ENGINE SELFTEST: %s" % ("FAIL" if fails else "PASS"))
sys.exit(1 if fails else 0)
