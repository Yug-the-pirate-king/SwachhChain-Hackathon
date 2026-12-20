import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "leaflet.heat";

const CENTER = [19.0176, 72.8562];

function createPopupElement(report) {
  const wrap = document.createElement("div");
  const title = document.createElement("strong");
  title.textContent = `${report.category} waste`;
  const idLine = document.createElement("div");
  idLine.textContent = report.id;
  const statusLine = document.createElement("div");
  statusLine.textContent = report.status;
  wrap.append(title, idLine, statusLine);
  return wrap;
}

function createSensorPopupElement(sensor) {
  const wrap = document.createElement("div");
  const title = document.createElement("strong");
  title.textContent = `${sensor.id} · simulated IoT bin`;
  const level = document.createElement("div");
  level.textContent = `${Math.round(sensor.fill_pct)}% full · ${sensor.stream} stream`;
  const status = document.createElement("div");
  status.textContent = sensor.pickup_required ? "Added to pickup route" : "No pickup required";
  wrap.append(title, level, status);
  return wrap;
}

export default function MapView({ reports = [], sensors = [], route = null, clusters = [], heat = true, selectedId = null, onSelectReport = null, className = "" }) {
  const host = useRef(null);
  const map = useRef(null);
  const overlays = useRef([]);
  const hasFitted = useRef(false);
  const lastRouteKey = useRef("");

  useEffect(() => {
    if (!host.current || map.current) return;
    map.current = L.map(host.current, { zoomControl: false, scrollWheelZoom: false }).setView(CENTER, 14);
    L.control.zoom({ position: "bottomright" }).addTo(map.current);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(map.current);
    return () => {
      map.current?.remove();
      map.current = null;
      hasFitted.current = false;
    };
  }, []);

  useEffect(() => {
    if (!map.current) return;
    overlays.current.forEach((layer) => layer.remove());
    overlays.current = [];
    if (heat && reports.length) {
      const layer = L.heatLayer(reports.map((r) => [r.lat, r.lng, r.status === "reported" ? 0.9 : 0.42]), {
        radius: 38, blur: 28, maxZoom: 16, gradient: { 0.25: "#9bd67c", 0.55: "#f2ce58", 0.8: "#f5783f", 1: "#dc3939" },
      }).addTo(map.current);
      overlays.current.push(layer);
    }
    clusters.forEach((cluster) => {
      if (!cluster.open_count) return;
      const tip = document.createElement("strong");
      tip.textContent = `${cluster.id} · ${cluster.ward} (${cluster.open_count} open)`;
      const zone = L.circle([cluster.lat, cluster.lng], {
        radius: 380,
        color: "#d96f49",
        weight: 1.5,
        dashArray: "4 4",
        fillColor: "#e88761",
        fillOpacity: 0.09,
      }).bindPopup(tip).addTo(map.current);
      overlays.current.push(zone);
    });
    sensors.forEach((sensor) => {
      const color = sensor.status === "critical" ? "#e65d47" : sensor.status === "attention" ? "#e1ad3c" : "#51a99a";
      const marker = L.circleMarker([sensor.lat, sensor.lng], {
        radius: sensor.status === "critical" ? 9 : 7,
        color: "#fff",
        weight: 2,
        fillColor: color,
        fillOpacity: 1,
      }).bindPopup(createSensorPopupElement(sensor));
      marker.addTo(map.current);
      overlays.current.push(marker);
    });
    reports.forEach((report) => {
      const isSelected = selectedId === report.id;
      const color = report.status === "collected" ? "#83bd56" : report.status === "verified" ? "#dfae42" : "#ea6a49";
      const marker = L.circleMarker([report.lat, report.lng], {
        radius: isSelected ? 10 : report.status === "reported" ? 8 : 6,
        color: isSelected ? "#183b2b" : "#fff",
        weight: isSelected ? 3 : 2,
        fillColor: color,
        fillOpacity: 1,
      }).bindPopup(createPopupElement(report));
      if (onSelectReport) {
        marker.on("click", () => onSelectReport(report.id));
      }
      marker.addTo(map.current);
      overlays.current.push(marker);
      if (isSelected) {
        marker.openPopup();
      }
    });
    const points = route?.geometry?.length > 1 ? route.geometry : route?.stops?.map((stop) => [stop.lat, stop.lng]);
    if (points?.length > 1) {
      const isRoad = route?.method?.includes("OSRM");
      const line = L.polyline(points, {
        color: "#254a34",
        weight: 4,
        opacity: 0.85,
        dashArray: isRoad ? undefined : "7 8",
      }).addTo(map.current);
      overlays.current.push(line);
      const depot = route.stops?.[0];
      if (depot?.id === "depot") {
        const depotEl = document.createElement("strong");
        depotEl.textContent = depot.name || "G/North Ward Depot · Dadar";
        const depotMarker = L.circleMarker([depot.lat, depot.lng], {
          radius: 7, color: "#183b2b", weight: 2.5, fillColor: "#c8ed70", fillOpacity: 1,
        }).bindPopup(depotEl).addTo(map.current);
        overlays.current.push(depotMarker);
      }
    }
    const routeKey = route?.stop_ids?.join(",") || route?.report_ids?.join(",") || "";
    const mappedPoints = [...reports, ...sensors].map((point) => [point.lat, point.lng]);
    if (mappedPoints.length && (!hasFitted.current || (routeKey && routeKey !== lastRouteKey.current))) {
      const bounds = L.latLngBounds(mappedPoints);
      map.current.fitBounds(bounds.pad(0.22), { maxZoom: 15 });
      hasFitted.current = true;
    } else if (!mappedPoints.length && !hasFitted.current) {
      map.current.setView(CENTER, 14);
    }
    lastRouteKey.current = routeKey;
  }, [reports, sensors, route, clusters, heat, selectedId, onSelectReport]);

  return <div ref={host} className={`map-canvas ${className}`} aria-label="Waste report hotspot map" />;
}
