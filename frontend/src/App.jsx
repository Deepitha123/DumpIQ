import React from "react";
import { useSimulation } from "./hooks/useSimulation";
import { Scene3D } from "./components/Scene3D";
import { HUD } from "./components/HUD";

function App() {
  const { state, connected } = useSimulation();

  return (
    <div className="app-container">
      <Scene3D state={state} />
      <HUD state={state} connected={connected} />
    </div>
  );
}

export default App;
