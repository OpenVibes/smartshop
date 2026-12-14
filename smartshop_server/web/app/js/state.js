// Shared state: who's signed in, collections (for pickers), the compare selection, and change listeners.
import { get } from "./api.js";

export const state = {
  me: null,
  currency: "INR",
  collections: [],
  compare: JSON.parse(localStorage.getItem("smartshop.compare") || "[]"),   // [{id, name, image}]
  view: localStorage.getItem("smartshop.view") || "grid",
  seen: new Set(),            // product ids already drawn once (new ones get the arrive animation)
};
const subs = new Set();
export const onChange = (fn) => { subs.add(fn); return () => subs.delete(fn); };
export const emit = (what) => subs.forEach((fn) => fn(what));

export async function loadCollections() {
  state.collections = (await get("/collections")).collections;
  emit("collections");
}

export function inCompare(id) { return state.compare.some((c) => c.id === id); }
export function toggleCompare(p) {
  if (inCompare(p.id)) state.compare = state.compare.filter((c) => c.id !== p.id);
  else {
    if (state.compare.length >= 6) state.compare.shift();
    state.compare.push({ id: p.id, name: p.name, image: p.image });
  }
  localStorage.setItem("smartshop.compare", JSON.stringify(state.compare));
  emit("compare");
}
export function clearCompare() {
  state.compare = [];
  localStorage.setItem("smartshop.compare", "[]");
  emit("compare");
}
export function setView(v) { state.view = v; localStorage.setItem("smartshop.view", v); }
