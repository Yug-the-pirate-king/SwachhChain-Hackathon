import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "leaflet.heat";

const CENTER = [28.3642, 79.4301];

export default function MapView({ reports = [], route = null, heat = true, className = "" }) {
  const host = useRef(null);
  const map = useRef(null);
  const overlays = useRef([]);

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
    reports.forEach((report) => {
      const color = report.status === "collected" ? "#83bd56" : report.status === "verified" ? "#dfae42" : "#ea6a49";
      const marker = L.circleMarker([report.lat, report.lng], {
        radius: report.status === "reported" ? 8 : 6, color: "#fff", weight: 2, fillColor: color, fillOpacity: 1,
      }).bindPopup(`<strong>${report.category} waste</strong><br/>${report.id}<br/>${report.status}`);
      marker.addTo(map.current);
      overlays.current.push(marker);
    });
    const points = route?.stops?.map((stop) => [stop.lat, stop.lng]);
    if (points?.length > 1) {
      const line = L.polyline(points, { color: "#254a34", weight: 4, opacity: 0.85, dashArray: "7 8" }).addTo(map.current);
      overlays.current.push(line);
    }
    if (reports.length) {
      const bounds = L.latLngBounds(reports.map((r) => [r.lat, r.lng]));
      map.current.fitBounds(bounds.pad(0.22), { maxZoom: 15 });
    } else map.current.setView(CENTER, 14);
  }, [reports, route, heat]);

  return <div ref={host} className={`map-canvas ${className}`} aria-label="Waste report hotspot map" />;
}
