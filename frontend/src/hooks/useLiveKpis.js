import { useEffect, useState } from "react";
import { io } from "socket.io-client";

// window.location.origin means this works unmodified on any host/IP the
// app is served from — no config needed when cloned onto another PC/wifi.
export default function useLiveKpis() {
  const [liveKpis, setLiveKpis] = useState(null);

  useEffect(() => {
    const socket = io(window.location.origin, {
      path: "/api/socketio",
      transports: ["websocket", "polling"],
    });

    socket.on("kpi_update", (payload) => {
      setLiveKpis(payload);
    });

    return () => {
      socket.disconnect();
    };
  }, []);

  return liveKpis;
}
