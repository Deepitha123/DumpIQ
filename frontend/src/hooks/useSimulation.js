import { useEffect, useState } from "react";
import { io } from "socket.io-client";

export function useSimulation() {
  const [state, setState] = useState(null);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    // Connect to Port 8000 DumpMap Server
    const socket = io("http://localhost:8000");

    socket.on("connect", () => {
      setConnected(true);
      console.log("[useSimulation] Connected to DumpMap SocketIO");
    });

    socket.on("disconnect", () => {
      setConnected(false);
      console.log("[useSimulation] Disconnected from DumpMap SocketIO");
    });

    socket.on("state", (newState) => {
      setState(newState);
    });

    return () => {
      socket.disconnect();
    };
  }, []);

  return { state, connected };
}
