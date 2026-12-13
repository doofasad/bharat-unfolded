// dashboard/app/Stepper.js

const STAGES = [
  { key: "proposed", label: "Proposed" },
  { key: "written", label: "Written" },
  { key: "reviewed", label: "Reviewed" },
  { key: "voiced", label: "Voiced" },
  { key: "built", label: "Built" },
  { key: "posted", label: "Posted" },
];

const STATUS_LABELS = {
  proposed: "Proposed",
  built: "Built",
  posted: "Posted",
  blocked: "Blocked",
};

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
    display: "flex",
    alignItems: "flex-start",
    justifyContent: "space-between",
    gap: 12,
    marginBottom: 18,
  },
  titleBlock: {
    minWidth: 0,
  },
  title: {
    fontSize: 17,
    lineHeight: 1.3,
    fontWeight: 700,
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
  statusPill: {
    flexShrink: 0,
    fontSize: 11,
    lineHeight: 1.2,
    fontWeight: 700,
    letterSpacing: "0.02em",
    padding: "4px 8px",
    borderRadius: 999,
    border: "1px solid var(--step-pill-border)",
    backgroundColor: "var(--step-pill-bg)",
    color: "var(--step-pill-ink)",
    whiteSpace: "nowrap",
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
    boxSizing: "border-box",
  },
  rail: {
    position: "absolute",
    top: 30,
    bottom: 0,
    left: 13,
    width: 2,
    borderRadius: 999,
  },
  railDone: {
    backgroundColor: "var(--step-rail-done)",
  },
  railPending: {
    backgroundColor: "var(--step-rail-pending)",
  },
  iconBase: {
    width: 28,
    height: 28,
    borderRadius: 999,
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    flexShrink: 0,
    position: "relative",
    zIndex: 1,
    boxSizing: "border-box",
  },
  iconDone: {
    backgroundColor: "var(--step-done)",
    border: "2px solid var(--step-done)",
    color: "var(--step-icon-white)",
  },
  iconCurrent: {
    backgroundColor: "var(--step-icon-surface)",
    border: "2px solid var(--step-current)",
  },
  iconBlocked: {
    backgroundColor: "var(--step-blocked)",
    border: "2px solid var(--step-blocked)",
    color: "var(--step-icon-white)",
  },
  iconFuture: {
    backgroundColor: "var(--step-icon-surface)",
    border: "2px solid var(--step-pill-border)",
  },
  currentDot: {
    width: 9,
    height: 9,
    borderRadius: 999,
    backgroundColor: "var(--step-current)",
    display: "block",
  },
  futureDot: {
    width: 7,
    height: 7,
    borderRadius: 999,
    border: "2px solid var(--step-pill-border)",
    backgroundColor: "var(--step-icon-surface)",
    boxSizing: "border-box",
    display: "block",
  },
  blockedMark: {
    fontSize: 15,
    lineHeight: 1,
    fontWeight: 800,
  },
  body: {
    flex: 1,
    minWidth: 0,
    paddingTop: 2,
  },
  row: {
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 10,
  },
  stageName: {
    fontSize: 14,
    lineHeight: 1.35,
    fontWeight: 600,
    color: "var(--step-text)",
    overflowWrap: "anywhere",
  },
  stageNameFuture: {
    color: "var(--step-muted)",
    fontWeight: 500,
  },
  statePill: {
    flexShrink: 0,
    fontSize: 10,
    lineHeight: 1.2,
    fontWeight: 700,
    letterSpacing: "0.04em",
    textTransform: "uppercase",
    padding: "3px 7px",
    borderRadius: 999,
    border: "1px solid var(--step-pill-border)",
    backgroundColor: "var(--step-pill-bg)",
    color: "var(--step-muted)",
    whiteSpace: "nowrap",
  },
  statePillCurrent: {
    borderColor: "var(--step-current-border)",
    backgroundColor: "var(--step-current-bg)",
    color: "var(--step-current-text)",
  },
  statePillBlocked: {
    borderColor: "var(--step-reason-border)",
    backgroundColor: "var(--step-reason-bg)",
    color: "var(--step-blocked-text)",
  },
  time: {
    marginTop: 2,
    fontSize: 12,
    lineHeight: 1.45,
    color: "var(--step-time)",
  },
  reason: {
    marginTop: 6,
    fontSize: 12.5,
    lineHeight: 1.45,
    color: "var(--step-reason-text)",
    backgroundColor: "var(--step-reason-bg)",
    border: "1px solid var(--step-reason-border)",
    borderLeft: "3px solid var(--step-blocked)",
    borderRadius: 8,
    padding: "8px 10px",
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

function formatTime(value) {
  if (!value) return null;

  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return new Intl.DateTimeFormat("en-IN", { timeZone: "Asia/Kolkata", day: "2-digit", month: "short", year: "numeric" })
      .format(new Date(value + "T00:00:00+05:30"));
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;

  return timeFormatter
    .format(date)
    .replace(/\b(am|pm)\b/i, (match) => match.toUpperCase());
}

function statusPillStyle(status) {
  if (status === "blocked") {
    return {
      ...styles.statusPill,
      borderColor: "var(--step-reason-border)",
      backgroundColor: "var(--step-reason-bg)",
      color: "var(--step-blocked-text)",
    };
  }

  if (status === "posted") {
    return {
      ...styles.statusPill,
      borderColor: "var(--step-done-border)",
      backgroundColor: "var(--step-done-bg)",
      color: "var(--step-done-text)",
    };
  }

  if (status === "built") {
    return {
      ...styles.statusPill,
      borderColor: "var(--step-current-border)",
      backgroundColor: "var(--step-current-bg)",
      color: "var(--step-current-text)",
    };
  }

  return styles.statusPill;
}

function iconForState(state) {
  if (state === "done") {
    return (
      <svg
        width="14"
        height="14"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        <path d="M20 6 9 17l-5-5" />
      </svg>
    );
  }

  if (state === "blocked") {
    return <span style={styles.blockedMark}>!</span>;
  }

  if (state === "current") {
    return <span style={styles.currentDot} />;
  }

  return <span style={styles.futureDot} />;
}

export default function Stepper({ episode }) {
  if (!episode) return null;

  const stages = episode.stages || {};
  const isBlocked = episode.status === "blocked";

  const lastDoneIndex = STAGES.reduce((last, stage, i) => stages[stage.key] ? i : last, -1);
  const blockedIndex = STAGES.findIndex((stage) => stage.key === episode.blocked_stage);
  const isPosted = episode.status === "posted";
  const currentIndex = isPosted ? STAGES.length : isBlocked && blockedIndex >= 0
    ? blockedIndex : Math.min(STAGES.length - (isBlocked ? 1 : 0), lastDoneIndex + 1);

  const statusLabel = STATUS_LABELS[episode.status] || episode.status;

  return (
    <section
      aria-label={episode.title || episode.slug}
      data-status={episode.status}
      style={styles.root}
    >
      <div style={styles.header}>
        <div style={styles.titleBlock}>
          <div style={styles.title}>{episode.title || episode.slug}</div>
          {episode.slug ? <div style={styles.slug}>{episode.slug}</div> : null}
        </div>

        {statusLabel ? (
          <div style={statusPillStyle(episode.status)}>{statusLabel}</div>
        ) : null}
      </div>

      <ol style={styles.list}>
        {STAGES.map((stage, index) => {
          const value = stages[stage.key];
          const formattedTime = formatTime(value);

          let state;
          if (isBlocked && index === currentIndex) {
            state = "blocked";
          } else if (isPosted || (index < currentIndex && (index <= lastDoneIndex || (isBlocked && blockedIndex >= 0)))) {
            state = "done";
          } else if (index === currentIndex) {
            state = "current";
          } else {
            state = "future";
          }

          const iconStyle =
            state === "done"
              ? { ...styles.iconBase, ...styles.iconDone }
              : state === "blocked"
                ? { ...styles.iconBase, ...styles.iconBlocked }
                : state === "current"
                  ? { ...styles.iconBase, ...styles.iconCurrent }
                  : { ...styles.iconBase, ...styles.iconFuture };

          const statePillStyle =
            state === "blocked"
              ? { ...styles.statePill, ...styles.statePillBlocked }
              : state === "current"
                ? { ...styles.statePill, ...styles.statePillCurrent }
                : styles.statePill;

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
                paddingBottom: index === STAGES.length - 1 ? 0 : 16,
              }}
            >
              {index < STAGES.length - 1 ? (
                <span
                  aria-hidden="true"
                  style={{
                    ...styles.rail,
                    ...(state === "done"
                      ? styles.railDone
                      : styles.railPending),
                  }}
                />
              ) : null}

              <span aria-hidden="true" style={iconStyle}>
                {iconForState(state)}
              </span>

              <div style={styles.body}>
                <div style={styles.row}>
                  <span
                    style={{
                      ...styles.stageName,
                      ...(state === "future" ? styles.stageNameFuture : null),
                    }}
                  >
                    <span style={styles.srOnly}>{state}: </span>
                    {stage.label}
                  </span>

                  {state !== "done" ? (
                    <span style={statePillStyle}>{state}</span>
                  ) : null}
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
    </section>
  );
}
