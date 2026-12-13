// dashboard/app/Stepper.js

import { memo } from "react";

const STAGES = [
  { key: "proposed", label: "Proposed" },
  { key: "written", label: "Written" },
  { key: "reviewed", label: "Reviewed" },
  { key: "voiced", label: "Voiced" },
  { key: "built", label: "Built" },
  { key: "posted", label: "Posted" },
];

const dateOnlyFormatter = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata",
  day: "2-digit",
  month: "short",
  year: "numeric",
});

const timeFormatter = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata",
  day: "2-digit",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hour12: true,
});

const styles = {
  root: {
    width: "100%",
    boxSizing: "border-box",
    color: "var(--step-text)",
    fontFamily:
      'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
  },
  header: {
    marginBottom: 10,
  },
  titleBlock: {
    minWidth: 0,
  },
  title: {
    margin: 0,
    fontSize: 22,
    lineHeight: 1.28,
    fontWeight: 650,
    letterSpacing: "-0.02em",
    overflowWrap: "anywhere",
  },
  slug: {
    marginTop: 3,
    fontSize: 11,
    lineHeight: 1.4,
    color: "var(--step-muted)",
    fontFamily:
      'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace',
    overflowWrap: "anywhere",
  },
  list: {
    listStyle: "none",
    margin: 0,
    padding: 0,
  },
  item: {
    position: "relative",
    display: "flex",
    gap: 12,
    alignItems: "flex-start",
    boxSizing: "border-box",
    minHeight: 60,
  },
  band: {
    position: "absolute",
    left: -8,
    right: -8,
    top: -3,
    bottom: -3,
    borderRadius: 8,
    backgroundColor: "var(--step-band)",
    zIndex: 0,
  },
  // A track, not a line: hairline weight, running from under one marker to the next.
  rail: {
    position: "absolute",
    // From this marker's centre to the next marker's centre, so consecutive segments meet
    // exactly at each circle and the track reads as one continuous line behind them.
    top: 14,
    bottom: -14,
    left: 10.25,
    width: 1.5,
    zIndex: 0,
  },
  railDone: {
    backgroundColor: "var(--step-rail-done)",
  },
  railComplete: {
    backgroundColor: "var(--step-done)",
  },
  railPending: {
    backgroundColor: "var(--step-rail-pending)",
  },
  iconBase: {
    width: 22,
    height: 22,
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    flexShrink: 0,
    position: "relative",
    zIndex: 1,
    boxSizing: "border-box",
    marginTop: 3,
  },
  iconDone: {
    borderRadius: 999,
    backgroundColor: "var(--step-done)",
    color: "var(--step-icon-white)",
  },
  // The current stage is a filled accent circle carrying its number, the way the reference
  // screenshots do it. Blocked is the same accent but a square, and it keeps its reason line,
  // so the two never read as the same state.
  iconCurrent: {
    borderRadius: 999,
    backgroundColor: "var(--step-accent)",
  },
  iconBlocked: {
    borderRadius: 3,
    backgroundColor: "var(--step-blocked)",
  },
  iconFuture: {
    borderRadius: 999,
    border: "1.5px solid var(--step-rail-pending)",
    // Opaque, because the track now runs behind the markers: a hollow marker would show the
    // line straight through its middle.
    backgroundColor: "var(--panel)",
  },
  markerNumber: {
    fontSize: 11,
    lineHeight: 1,
    fontWeight: 650,
    fontVariantNumeric: "tabular-nums",
    letterSpacing: 0,
  },
  currentDot: {
    width: 8,
    height: 8,
    borderRadius: 999,
    backgroundColor: "var(--step-accent)",
    display: "block",
  },
  body: {
    flex: 1,
    minWidth: 0,
    position: "relative",
    zIndex: 1,
  },
  row: {
    display: "flex",
    alignItems: "baseline",
    justifyContent: "space-between",
    gap: 10,
    minHeight: 22,
    paddingTop: 2,
  },
  stageName: {
    fontSize: 15.5,
    lineHeight: 1.4,
    fontWeight: 450,
    color: "var(--step-text)",
    overflowWrap: "anywhere",
  },
  stageNameFuture: {
    color: "var(--step-muted)",
    fontWeight: 400,
  },
  stageNameCurrent: {
    fontWeight: 700,
  },
  time: {
    marginTop: 3,
    overflowWrap: "anywhere",
    fontSize: 12.5,
    lineHeight: 1.45,
    color: "var(--step-time)",
  },
  reason: {
    marginTop: 8,
    marginBottom: 2,
    paddingLeft: 9,
    borderLeft: "2px solid var(--step-reason-border)",
    fontSize: 12.5,
    lineHeight: 1.45,
    color: "var(--step-reason-text)",
    overflowWrap: "anywhere",
  },
  srOnly: {
    position: "absolute",
    width: 1,
    height: 1,
    padding: 0,
    margin: -1,
    overflow: "hidden",
    clip: "rect(0 0 0 0)",
    whiteSpace: "nowrap",
    border: 0,
  },
};

// One bad timestamp must not be able to take the list down: Intl.format throws RangeError on an
// invalid date, and there is no error boundary above this. An unreadable value renders as no
// time at all, which is the same thing the page shows for a time that was never recorded.
function formatTime(value) {
  if (typeof value !== "string" || !value) return null;

  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    const date = new Date(`${value}T00:00:00+05:30`);
    return Number.isNaN(date.getTime()) ? null : dateOnlyFormatter.format(date);
  }

  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? null
    : timeFormatter.format(date).replace(/\b(am|pm)\b/i, (match) => match.toUpperCase());
}

function iconForState(state, number) {
  if (state === "done") {
    return (
      <svg
        width="11"
        height="11"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="3.4"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        <path d="M20 6 9 17l-5-5" />
      </svg>
    );
  }

  if (state === "blocked") {
    return (
      <span style={{ ...styles.markerNumber, color: "var(--step-on-accent)" }} aria-hidden="true">
        {number}
      </span>
    );
  }

  return (
    <span
      style={{
        ...styles.markerNumber,
        color: state === "current" ? "var(--step-on-accent)" : "var(--step-muted)",
      }}
      aria-hidden="true"
    >
      {number}
    </span>
  );
}

function Stepper({ episode }) {
  if (!episode) return null;

  const stages = episode.stages || {};
  const isBlocked = episode.status === "blocked";

  // A stage is done because it has a timestamp (or the episode is posted), never because of its
  // position. Deriving state from an index fabricated completion for gaps and erased it after a
  // stale blocked_stage; anomalous data now looks anomalous instead of being papered over.
  const blockedIndex = STAGES.findIndex((stage) => stage.key === episode.blocked_stage);
  const firstMissingIndex = STAGES.findIndex((stage) => !stages[stage.key]);
  const isPosted = episode.status === "posted";
  // A stage with no timestamp but with later stages that have one was still completed: a review
  // cannot exist without a script. Its time was never recorded, so it reads as done with a dash
  // and the current stage is the one after the last recorded stage, not the hole in the middle.
  const lastRecordedIndex = STAGES.reduce((last, stage, i) => (stages[stage.key] ? i : last), -1);
  const currentIndex =
    isPosted || firstMissingIndex === -1
      ? STAGES.length
      : blockedIndex >= 0
        ? blockedIndex
        : Math.max(firstMissingIndex, lastRecordedIndex + 1);

  return (
    <div data-status={episode.status} style={styles.root}>
      <div style={styles.header}>
        <div style={styles.titleBlock}>
          <h3 style={styles.title}>{episode.title || episode.slug}</h3>
          {episode.slug ? <div style={styles.slug}>{episode.slug}</div> : null}
        </div>
      </div>

      <ol style={styles.list}>
        {STAGES.map((stage, index) => {
          const value = stages[stage.key];
          const formattedTime = formatTime(value);

          let state;
          if (isBlocked && blockedIndex >= 0 && index === blockedIndex) state = "blocked";
          else if (isPosted || stages[stage.key] || index < currentIndex) state = "done";
          // A blocked episode's current stage is the blocked one, so nothing else claims current.
          else if (index === currentIndex && !isBlocked) state = "current";
          else state = "future";

          const iconStyle =
            state === "done"
              ? { ...styles.iconBase, ...styles.iconDone }
              : state === "blocked"
                ? { ...styles.iconBase, ...styles.iconBlocked }
                : state === "current"
                  ? { ...styles.iconBase, ...styles.iconCurrent }
                  : { ...styles.iconBase, ...styles.iconFuture };

          const nameStyle = {
            ...styles.stageName,
            ...(state === "future" ? styles.stageNameFuture : null),
            ...(state === "current" || state === "blocked" ? styles.stageNameCurrent : null),
          };

          return (
            <li
              key={stage.key}
              data-stage={stage.key}
              data-state={state}
              aria-current={
                state === "current" || state === "blocked" ? "step" : undefined
              }
              style={{
                ...styles.item,
                paddingBottom: index === STAGES.length - 1 ? 0 : 28,
              }}
            >
              {index < STAGES.length - 1 ? (
                <span
                  aria-hidden="true"
                  className="step-rail"
                  style={{
                    ...styles.rail,
                    // One accent, on the segment entering the current marker, and nothing else.
                    // Behind it the track is the done colour wherever the stage above it is done,
                    // and hairline only ahead of the current stage. On a finished episode the
                    // whole track is the done colour: there the line is proof, not a path ahead.
                    ...(index === currentIndex - 1
                      ? styles.railDone
                      : isPosted
                        ? styles.railComplete
                        : state === "done"
                          ? styles.railDone
                          : styles.railPending),
                  }}
                />
              ) : null}

              <span aria-hidden="true" className="step-icon" style={iconStyle}>
                {iconForState(state, index + 1)}
              </span>

              <div style={styles.body}>
                <div style={styles.row}>
                  <span style={nameStyle}>
                    <span style={styles.srOnly}>{state}: </span>
                    {stage.label}
                  </span>
                </div>

                {formattedTime ? (
                  <div style={styles.time}>
                    <time dateTime={value}>{formattedTime}</time>
                  </div>
                ) : state === "done" ? <div style={styles.time}>—</div> : null}

                {state === "blocked" && episode.reason ? (
                  <div style={styles.reason}>{episode.reason}</div>
                ) : null}
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

export default memo(Stepper);
