"use strict";
let map=null,tiles=null,settings=null,timeout=null,loaded=0;
window.locationMapState='loading';
const el=id=>document.getElementById(id);

function unavailable() {
  window.locationMapState='offline';
  if(tiles && map.hasLayer(tiles)) map.removeLayer(tiles);
  el('status').hidden=false;
  el('status-title').textContent='Straßenkarte zurzeit nicht erreichbar';
  el('status-text').textContent='Internetverbindung oder Kartenanbieter prüfen. Aufnahmedatum, Koordinaten und alle Funktionen der Bildersammlung bleiben auch ohne Karte verfügbar.';
  el('retry').hidden=false;
}

function loadTiles() {
  clearTimeout(timeout);loaded=0;
  if(tiles && map.hasLayer(tiles)) map.removeLayer(tiles);
  window.locationMapState='loading';
  el('status').hidden=false;el('retry').hidden=true;
  el('status-title').textContent='Straßenkarte wird geladen …';
  el('status-text').textContent='Eine Internetverbindung ist erforderlich. Fotos und Bildpfade werden nicht übertragen.';
  const credit=document.createElement('a');credit.href=settings.license_url;
  credit.textContent=settings.attribution;credit.rel='noreferrer';
  tiles=L.tileLayer(settings.tile_url,{minZoom:0,maxZoom:19,updateWhenIdle:true,updateWhenZooming:false,keepBuffer:0,
    attribution:credit.outerHTML});
  tiles.on('tileload',()=>{loaded++;window.locationMapState='partial';el('status').hidden=true;});
  tiles.on('loading',()=>{window.locationMapState='loading';});
  tiles.on('load',()=>{if(!loaded)unavailable();else {window.locationMapState='ready';clearTimeout(timeout);}});
  tiles.addTo(map);
  timeout=setTimeout(()=>{if(!loaded)unavailable();},8000);
}
el('retry').onclick=loadTiles;

async function start() {
  try {
    const response=await fetch('config');
    if(!response.ok) throw new Error('Konfiguration nicht verfügbar');
    settings=await response.json();
    if(Math.abs(settings.latitude)>85.05112878) {
      el('status-title').textContent='Aufnahmeort außerhalb der Straßenkarte';
      el('status-text').textContent='Die Kartenprojektion kann diesen Polbereich nicht darstellen. Die genauen GPS-Koordinaten bleiben oben sichtbar.';
      window.locationMapState='unsupported';return;
    }
    const point=[settings.latitude,settings.longitude];
    map=L.map('map').setView(point,14);
    L.circleMarker(point,{radius:9,color:'#fff',weight:3,fillColor:'#dd382e',fillOpacity:1}).addTo(map).bindTooltip('Aufnahmeort');
    L.control.scale({imperial:false}).addTo(map);
    loadTiles();
  } catch(error) {
    el('status-title').textContent='Karte nicht verfügbar';
    el('status-text').textContent='Das Kartenfenster kann geschlossen werden. Die Bildersammlung ist weiterhin benutzbar.';
    window.locationMapState='error';
  }
}
start();
