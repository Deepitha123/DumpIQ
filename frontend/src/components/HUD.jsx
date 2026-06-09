import React from "react";

export function HUD({ state, connected }) {
  if (!state) return null;

  const {
    step,
    trucks,
    safezone_stats: szStats,
    regions,
    height,
    rows,
    cols,
  } = state;

  // Compute average height of the entire polygon dump area (non-boundary cells)
  const nonBoundaryHeights = [];
  if (height && state.occupancy) {
    for (let i = 0; i < height.length; i++) {
      // 3 = BOUNDARY, 5 = HAUL_ROAD, 6 = EXIT_ROAD
      const occ = state.occupancy[i];
      if (occ !== 3 && occ !== 5 && occ !== 6) {
        nonBoundaryHeights.push(height[i]);
      }
    }
  }
  const avgHeight = nonBoundaryHeights.length
    ? (nonBoundaryHeights.reduce((a, b) => a + b, 0) / nonBoundaryHeights.length).toFixed(2)
    : "0.00";
  const maxHeight = nonBoundaryHeights.length
    ? Math.max(...nonBoundaryHeights).toFixed(1)
    : "0.0";

  return (
    <div className="hud-sidebar">
      <header className="hud-header">
        <h1 className="hud-title">DumpIQ V2</h1>
        <div className={`connection-badge ${connected ? "connected" : "disconnected"}`}>
          {connected ? "LIVE" : "DISCONNECTED"}
        </div>
      </header>

      <section className="hud-section">
        <h2>Simulation Stats</h2>
        <div className="hud-row">
          <span className="hud-label">Current Step:</span>
          <span className="hud-value highlight">{step}</span>
        </div>
        <div className="hud-row">
          <span className="hud-label">Avg Dump Height:</span>
          <span className="hud-value">{avgHeight} m</span>
        </div>
        <div className="hud-row">
          <span className="hud-label">Max Height:</span>
          <span className="hud-value">{maxHeight} m</span>
        </div>
      </section>

      <section className="hud-section">
        <h2>Autonomous Trucks (Port 8001)</h2>
        <div className="truck-list">
          {trucks && trucks.length > 0 ? (
            trucks.map((t) => {
              const trkColor = `rgb(${t.color[0]}, ${t.color[1]}, ${t.color[2]})`;
              return (
                <div key={t.id} className="truck-card">
                  <div className="truck-card-header">
                    <span className="truck-dot" style={{ backgroundColor: trkColor }}></span>
                    <span className="truck-id">{t.id}</span>
                    <span className={`truck-state-badge state-${t.state.toLowerCase()}`}>
                      {t.state}
                    </span>
                  </div>
                  <div className="truck-card-body">
                    <div className="hud-subrow">
                      <span>Dumps:</span>
                      <strong>{t.dumps_completed}</strong>
                    </div>
                    <div className="hud-subrow">
                      <span>Cell:</span>
                      <strong>{`[${t.cell[0]}, ${t.cell[1]}]`}</strong>
                    </div>
                    {t.backoff > 0 && (
                      <div className="hud-subrow warning">
                        <span>Backoff:</span>
                        <strong>{t.backoff} steps</strong>
                      </div>
                    )}
                  </div>
                </div>
              );
            })
          ) : (
            <p className="no-data">Waiting for truck agents...</p>
          )}
        </div>
      </section>

      <section className="hud-section">
        <h2>SafeZone Monitor</h2>
        {szStats ? (
          <div className="safety-grid">
            <div className="safety-header">
              <span className="hud-label">Dump Stability Index:</span>
              <span className={`hud-value safety-pct ${szStats.safe_pct > 80 ? "good" : "warning"}`}>
                {szStats.safe_pct}% SAFE
              </span>
            </div>
            <div className="safety-breakdown">
              <div className="hud-subrow">
                <span>Cooling cells:</span>
                <span className="cooling-val">{szStats.cooling}</span>
              </div>
              <div className="hud-subrow">
                <span>Slope exceeded (&gt;25°):</span>
                <span className="slope-val">{szStats.too_steep}</span>
              </div>
              <div className="hud-subrow">
                <span>Overload (&gt;18m):</span>
                <span className="overload-val">{szStats.overload}</span>
              </div>
            </div>
          </div>
        ) : (
          <p className="no-data">Loading safety metrics...</p>
        )}
      </section>

      <section className="hud-section legend-section">
        <h2>Grid Legend</h2>
        <div className="legend-grid">
          <div className="legend-item">
            <span className="legend-box" style={{ backgroundColor: "#c8a96e" }}></span>
            <span>Empty Ground</span>
          </div>
          <div className="legend-item">
            <span className="legend-box" style={{ backgroundColor: "#b5651d" }}></span>
            <span>Low Pile</span>
          </div>
          <div className="legend-item">
            <span className="legend-box" style={{ backgroundColor: "#cc4a1a" }}></span>
            <span>Mid Pile</span>
          </div>
          <div className="legend-item">
            <span className="legend-box" style={{ backgroundColor: "#ff1a00" }}></span>
            <span>Peak Pile</span>
          </div>
          <div className="legend-item">
            <span className="legend-box" style={{ backgroundColor: "#f5c518" }}></span>
            <span>Dump Lane</span>
          </div>
          <div className="legend-item">
            <span className="legend-box" style={{ backgroundColor: "#2e5a8e" }}></span>
            <span>Haul Road</span>
          </div>
          <div className="legend-item">
            <span className="legend-box" style={{ backgroundColor: "#1e6e5a" }}></span>
            <span>Exit Road</span>
          </div>
          <div className="legend-item">
            <span className="legend-box" style={{ backgroundColor: "#00ffcc", opacity: 0.6 }}></span>
            <span>Reservation</span>
          </div>
          <div className="legend-item">
            <span className="legend-box" style={{ backgroundColor: "#ff9900", opacity: 0.6 }}></span>
            <span>Too Steep</span>
          </div>
        </div>
      </section>
    </div>
  );
}
