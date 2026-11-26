"use strict";
const {tr, locale} = window.AtlasI18n;
OpenSeadragon.setString('Tooltips.ZoomIn', tr('Vergrößern'));
OpenSeadragon.setString('Tooltips.ZoomOut', tr('Verkleinern'));
OpenSeadragon.setString('Tooltips.Home', tr('Gesamte Karte (Pos1)'));
let viewer = null;
let info = null;
let bridge = null;
let currentView = new URLSearchParams(window.location.search).get("view");
if(!["similarity","free","folders"].includes(currentView)) currentView="similarity";
let generation = 0;
let folderRegions = [];
let foldersAbort = null;
const viewStates = new Map();
const base = new URL(".", window.location.href);
const byId = id => document.getElementById(id);
let timelineFilter={enabled:false,start:null,end:null,include_unknown:false};
let timelineData=null;
let timelineInitialized=false;
let timelineBusy=false;
let timelineAutoAttempted=false;
let timelineTimer=null;
let pendingSearchBounds=null;
let searchFilterKey=null;

if (window.qt && window.QWebChannel) {
  new QWebChannel(qt.webChannelTransport, channel => {
    bridge = channel.objects.native;
    bridge.fullscreenChanged.connect(setAtlasFullscreen);
    bridge.isFullscreen(setAtlasFullscreen);
    bridge.timelineProgress.connect((done,total)=>{
      timelineBusy=true;
      byId("timeline-status").textContent=tr('Aufnahmezeiten einlesen: {done} / {total}',{done:done.toLocaleString(locale),total:total.toLocaleString(locale)});
      byId("timeline-read").disabled=true;
      byId("timeline-cancel").hidden=false;
      byId("timeline-cancel").disabled=false;
    });
    bridge.timelineReady.connect(()=>{timelineBusy=false;byId("timeline-cancel").hidden=true;});
    if(timelineInitialized) byId("timeline-read").disabled=false;
    bridge.setTimelineVisibility(!byId("timeline").hidden);
  });
}

function setAtlasFullscreen(enabled) {
  document.body.dataset.fullscreen=String(enabled);
  const button=byId("fullscreen");
  button.title=enabled ? tr("Vollbild verlassen (Esc / F11)") : tr("Vollbild (F11)");
  button.setAttribute("aria-label",button.title);
  button.setAttribute("aria-pressed",String(enabled));
  button.textContent=enabled ? "×" : "⛶";
}
byId("fullscreen").onclick=()=>bridge?.toggleFullscreen();

function withTimeline(url,filter=timelineFilter,revision=null,searchKey=searchFilterKey) {
  if(searchKey) url.searchParams.set('search',searchKey);
  if(filter?.enabled) {
    url.searchParams.set("timeline","1");
    if(filter.start) url.searchParams.set("from",filter.start);
    if(filter.end) url.searchParams.set("to",filter.end);
    url.searchParams.set("undated",filter.include_unknown ? "1" : "0");
    if(revision!==null) url.searchParams.set("dates",String(revision));
  }
  return url;
}
// Treat EXIF camera clock values as calendar values, without browser timezone
// conversion (including daylight-saving gaps). They have no implicit timezone.
const timeNumber=value=>value ? Date.parse(value+"Z")/1000 : NaN;
const timeText=value=>new Date(value*1000).toISOString().slice(0,19);

function updateTimelineFields() {
  if(!timelineData) return;
  const start=timelineFilter.start||timelineData.start||"";
  const end=timelineFilter.end||timelineData.end||"";
  byId("timeline-start").value=start;
  byId("timeline-end").value=end;
  byId("timeline-enabled").checked=timelineFilter.enabled;
  byId("timeline-unknown").checked=timelineFilter.include_unknown;
  const lo=timeNumber(timelineData.start),hi=timeNumber(timelineData.end);
  const valid=Number.isFinite(lo)&&Number.isFinite(hi);
  for(const id of ["timeline-start","timeline-end","timeline-enabled","timeline-from-range","timeline-to-range"])
    byId(id).disabled=!valid;
  document.querySelectorAll("[data-timeline-days]").forEach(b=>b.disabled=!valid);
  for(const id of ["timeline-from-range","timeline-to-range"]) {
    byId(id).min=valid ? lo : 0;byId(id).max=valid ? Math.max(lo+1,hi) : 1;
  }
  byId("timeline-from-range").value=valid ? Math.max(lo,Math.min(hi,timeNumber(start))) : 0;
  byId("timeline-to-range").value=valid ? Math.max(lo,Math.min(hi,timeNumber(end))) : 1;
  const a=valid&&hi>lo ? 100*(Number(byId("timeline-from-range").value)-lo)/(hi-lo) : 0;
  const b=valid&&hi>lo ? 100*(Number(byId("timeline-to-range").value)-lo)/(hi-lo) : 100;
  byId("timeline-track").style.background=`linear-gradient(to right,#354a5c ${a}%,#72d9bf ${a}%,#72d9bf ${b}%,#354a5c ${b}%)`;
}

async function loadTimeline() {
  try {
    const response=await fetch(new URL("timeline",base));
    if(!response.ok) throw new Error(tr("Aufnahmezeiten konnten nicht geladen werden."));
    timelineData=await response.json();
    if(!timelineInitialized) {
      timelineFilter=timelineData.filter;
      timelineInitialized=true;
      if(timelineFilter.enabled) showTimeline(true);
    }
    updateTimelineFields();
    if(!timelineBusy) {
      const d=timelineData;
      byId("timeline-status").dataset.error="false";
      byId("timeline-status").textContent=tr('{dated} mit Aufnahmezeit · {unknown} ohne',{dated:d.dated.toLocaleString(locale),unknown:d.unknown.toLocaleString(locale)})+
        (d.pending ? tr(' · {count} noch einzulesen',{count:d.pending.toLocaleString(locale)}) : "")+
        (d.errors ? tr(' · {count} Lesefehler',{count:d.errors.toLocaleString(locale)}) : "");
      byId("timeline-read").disabled=!bridge;
    }
  } catch(error) {
    byId("timeline-status").textContent=error.message;
    byId("timeline-status").dataset.error="true";
  }
}

function showTimeline(visible) {
  byId("timeline").hidden=!visible;
  byId("timeline-toggle").setAttribute("aria-expanded",String(visible));
  byId("timeline-toggle").title=visible ? tr("Zeitraum schließen") : tr("Zeitraum nach Aufnahmezeitpunkt");
  bridge?.setTimelineVisibility(visible);
}
async function toggleAtlasTimeline() {
  const visible=byId("timeline").hidden;
  showTimeline(visible);
  if(visible) {
    await loadTimeline();
    if(timelineData?.pending && !timelineAutoAttempted && bridge) {
      timelineAutoAttempted=true;bridge.prepareTimeline();
    }
  }
}
window.toggleAtlasTimeline=toggleAtlasTimeline;
byId("timeline-toggle").onclick=toggleAtlasTimeline;
byId("timeline-close").onclick=()=>showTimeline(false);
byId("timeline-read").onclick=()=>{timelineAutoAttempted=true;bridge?.prepareTimeline();};
byId("timeline-cancel").onclick=()=>{byId("timeline-cancel").disabled=true;bridge?.cancelTimeline();};

function commitTimeline() {
  const start=byId("timeline-start").value||null,end=byId("timeline-end").value||null;
  if(start&&end&&timeNumber(start)>timeNumber(end)) {
    byId("timeline-status").textContent=tr("Der Startzeitpunkt liegt nach dem Endzeitpunkt.");
    byId("timeline-status").dataset.error="true";return;
  }
  timelineFilter={enabled:byId("timeline-enabled").checked,start,end,include_unknown:byId("timeline-unknown").checked};
  updateTimelineFields();
  clearTimeout(timelineTimer);
  timelineTimer=setTimeout(()=>{
    bridge?.setTimelineFilter(JSON.stringify(timelineFilter));
    reloadAtlas();
  },250);
}
for(const id of ["timeline-start","timeline-end"]) byId(id).onchange=()=>{byId("timeline-enabled").checked=true;commitTimeline();};
for(const id of ["timeline-enabled","timeline-unknown"]) byId(id).onchange=commitTimeline;
for(const [id,field,other] of [["timeline-from-range","start","timeline-to-range"],["timeline-to-range","end","timeline-from-range"]]) {
  byId(id).oninput=()=>{
    let value=Number(byId(id).value),bound=Number(byId(other).value);
    value=field==="start" ? Math.min(value,bound) : Math.max(value,bound);
    timelineFilter={...timelineFilter,[field]:timeText(value),enabled:true};
    updateTimelineFields();
  };
  byId(id).onchange=commitTimeline;
}
byId("timeline-reset").onclick=()=>{
  timelineFilter={enabled:false,start:timelineData?.start||null,end:timelineData?.end||null,include_unknown:false};
  updateTimelineFields();commitTimeline();
};
document.querySelectorAll("[data-timeline-days]").forEach(button=>button.onclick=()=>{
  if(!timelineData?.end) return;
  const end=timeNumber(timelineData.end);
  timelineFilter={...timelineFilter,enabled:true,end:timeText(end),start:timeText(Math.max(timeNumber(timelineData.start),end-Number(button.dataset.timelineDays)*86400))};
  updateTimelineFields();commitTimeline();
});

async function reloadAtlas(view=currentView) {
  if (!["similarity","free","folders"].includes(view)) return;
  const requestGeneration=++generation;
  const searchKey=searchFilterKey;
  if(viewer && info && viewer.world.getItemCount()) {
    const center=viewer.viewport.getCenter();
    viewStates.set(info.view,{revision:info.revision,center:{x:center.x,y:center.y},zoom:viewer.viewport.getZoom()});
  }
  currentView=view;
  try {
    await loadTimeline();
    if(requestGeneration!==generation) return;
    const filter={...timelineFilter};
    const endpoint=withTimeline(new URL("manifest",base),filter,null,searchKey); endpoint.searchParams.set("view",view);
    const response = await fetch(endpoint);
    if (!response.ok) throw new Error(tr("Projekt kann nicht geladen werden."));
    const data = await response.json();
    if(requestGeneration!==generation) return;
    info = data;
    document.body.dataset.view=view;
    folderRegions=[];
    if(foldersAbort) foldersAbort.abort();
    byId("folder-layer").replaceChildren();
    byId("folder-path").textContent="";
    const imageCount=info.mapped.toLocaleString(locale)+(filter.enabled || info.searchActive ? ' / '+info.mappedTotal.toLocaleString(locale) : '');
    const imageText=info.mapped===1&&!filter.enabled&&!info.searchActive ? tr('{count} Bild',{count:imageCount}) : tr('{count} Bilder',{count:imageCount});
    const sourceText=info.roots.length===1 ? tr('{count} Quelle',{count:info.roots.length.toLocaleString(locale)}) : tr('{count} Quellen',{count:info.roots.length.toLocaleString(locale)});
    byId("stats").textContent = `${imageText} · ${sourceText}`;
    byId("empty").hidden = info.mapped > 0;
    byId("notice").textContent = view === "folders" ? (info.stale ? tr("Ordnerkarte aktualisieren, um Änderungen zu übernehmen.") : "") :
      [info.model?.startsWith("demo:") ? tr("Ältere Bildmerkmale: Mit »Bilderkarte aktualisieren« auf KI umstellen.") : "",
       info.pending ? tr('{count} neue/geänderte Bilder: Für die Ähnlichkeitskarte »Kartieren / Aktualisieren« ausführen.',{count:info.pending.toLocaleString(locale)}) : ""].filter(Boolean).join(" · ");
    if(info.searchActive) byId('notice').textContent=[byId('notice').textContent,tr('Suchfilter aktiv')].filter(Boolean).join(' · ');
    byId("empty").querySelector("p").textContent=view === "folders" ? tr("Fotoordner hinzufügen und mit »Ordner aktualisieren« einlesen. Für diese Ansicht ist kein KI-Modell erforderlich.") : tr("Fotoordner hinzufügen und kartieren. Ähnliche Motive finden ihren Platz nebeneinander.");
    byId("empty").querySelector("h1").innerHTML=filter.enabled ? tr("Keine Bilder<br>im Zeitraum.") : tr("Ein neuer Blick<br>auf deine Bilder.");
    if(filter.enabled) byId("empty").querySelector("p").textContent=tr("Zeitraum erweitern, Bilder ohne Aufnahmezeitpunkt einbeziehen oder Filter deaktivieren.");
    if(info.searchActive) {
      byId('empty').querySelector('h1').innerHTML=tr('Keine Suchtreffer<br>in dieser Ansicht.');
      byId('empty').querySelector('p').textContent=tr('Mindestähnlichkeit verringern, Zeitraum erweitern oder den Suchfilter ausschalten.');
    }
    if (viewer) viewer.destroy();
    viewer = null;
    if (!info.mapped) return;
    viewer = OpenSeadragon({
      id:"map", showNavigationControl:false, showNavigator:true,
      navigatorPosition:"TOP_RIGHT", navigatorWidth:155, navigatorHeight:110,
      animationTime:0.35, blendTime:0.12, immediateRender:false,
      visibilityRatio:0.1, constrainDuringPan:false,
      maxZoomPixelRatio:8, minZoomImageRatio:0.7,
      imageLoaderLimit:4, maxImageCacheCount:160,
      tileRetryMax:2, tileRetryDelay:400,
      drawer:["webgl", "canvas"],
      gestureSettingsMouse:{clickToZoom:false, dblClickToZoom:true, scrollToZoom:true,
        flickEnabled:true, flickMinSpeed:140, flickMomentum:0.28},
      gestureSettingsTouch:{flickEnabled:true,flickMinSpeed:140,flickMomentum:0.28},
      gestureSettingsPen:{flickEnabled:true,flickMinSpeed:140,flickMomentum:0.28},
      tileSources:{
        width:info.width, height:info.height, tileSize:256, tileOverlap:0,
        minLevel:0, maxLevel:info.maxLevel,
        getTileUrl:(level,x,y) => withTimeline(new URL(`tile/${view}/${data.revision}/${level}/${x}/${y}.png?render=${data.renderVersion}`,base),filter,data.datesRevision,searchKey).href
      }
    });
    viewer.addHandler("canvas-click", event => {
      if (event.quick && !event.originalEvent.ctrlKey) identify(event.position, "open");
    });
    viewer.addHandler("canvas-press",()=>{
      // A new grab stops the previous glide at its visible position.
      viewer.viewport.panTo(viewer.viewport.getCenter(true),true);
    });
    viewer.addHandler("canvas-contextmenu", event => {
      event.preventDefault = true;
      identify(event.position, "context");
    });
    viewer.addHandler("canvas-scroll", () => setTimeout(updateMode, 0));
    viewer.addHandler("animation", () => {updateMode();positionFolderLabels();});
    viewer.addHandler("animation-finish", loadFolders);
    viewer.addHandler("canvas-drag-end", loadFolders);
    viewer.addHandler("resize", loadFolders);
    viewer.addHandler("open", () => {
      const state=viewStates.get(view);
      if(state && state.revision===data.revision) {
        viewer.viewport.panTo(new OpenSeadragon.Point(state.center.x,state.center.y),true);
        viewer.viewport.zoomTo(state.zoom,null,true);
      }
      updateMode();loadFolders();
      if (pendingSearchBounds) {
        const bounds=pendingSearchBounds;
        pendingSearchBounds=null;
        window.focusAtlasBounds(bounds);
      }
    });
    viewer.addHandler("tile-load-failed", () => {
      if (requestGeneration !== generation) return;
      byId("notice").textContent = tr("Einige Kacheln konnten nicht geladen werden. Karte aktualisieren oder Quelle prüfen.");
    });
  } catch (error) {
    byId("notice").textContent = error.message;
  }
}

function updateMode() {
  if (!viewer || !viewer.world.getItemCount()) return;
  const pixelsPerWorld = viewer.viewport.viewportToImageZoom(viewer.viewport.getZoom()) * info.nativeScale;
  byId("mode").textContent = info.view === "folders" ? tr("Ordnerstruktur · Flächen nach Bildanzahl") :
    info.view === "free" ? (pixelsPerWorld * 256 < 6 ? tr("Ähnlichkeitskarte · Bildfarben-Übersicht") : tr("Ähnlichkeitskarte")) : pixelsPerWorld * 256 < 6 ? tr("Bildraster · Bildfarben-Übersicht") :
    pixelsPerWorld <= 1 ? tr("Bildraster · Vorschaubilder") : tr("Bildraster · Originalauflösung");
}

async function identify(position, action) {
  if (!viewer) return;
  const image = viewer.viewport.viewportToImageCoordinates(viewer.viewport.pointFromPixel(position));
  const x = image.x / info.nativeScale + info.offsetX;
  const y = image.y / info.nativeScale + info.offsetY;
  const endpoint = new URL("hit",base);
  withTimeline(endpoint,info.dateFilter);
  endpoint.searchParams.set("x",x); endpoint.searchParams.set("y",y);
  endpoint.searchParams.set("view",info.view);
  try {
    const response = await fetch(endpoint);
    const hit = await response.json();
    if (hit && bridge) bridge.imageAction(hit.id,action);
    else if (hit) byId("notice").textContent = hit.path;
  } catch (_) { byId("notice").textContent = tr("Bild konnte nicht ausgewählt werden."); }
}

async function loadFolders() {
  if(!viewer || info?.view!=="folders" || !viewer.world.getItemCount()) return;
  if(foldersAbort) foldersAbort.abort();
  foldersAbort=new AbortController();
  const requestGeneration=generation;
  const b=viewer.viewport.getBounds(true);
  const a=viewer.viewport.viewportToImageCoordinates(new OpenSeadragon.Point(b.x,b.y));
  const z=viewer.viewport.viewportToImageCoordinates(new OpenSeadragon.Point(b.x+b.width,b.y+b.height));
  const endpoint=withTimeline(new URL("folders",base),info.dateFilter);
  const params={x0:a.x/info.nativeScale+info.offsetX,y0:a.y/info.nativeScale+info.offsetY,
    x1:z.x/info.nativeScale+info.offsetX,y1:z.y/info.nativeScale+info.offsetY,
    scale:viewer.viewport.viewportToImageZoom(viewer.viewport.getZoom())*info.nativeScale};
  for(const [key,value] of Object.entries(params)) endpoint.searchParams.set(key,value);
  try {
    const response=await fetch(endpoint,{signal:foldersAbort.signal});
    if(!response.ok) throw new Error("Ordnergruppen konnten nicht geladen werden.");
    const rows=await response.json();
    if(requestGeneration!==generation || info.view!=="folders") return;
    folderRegions=rows;
    const elements=rows.map(region=>{
      const element=document.createElement("div");
      element.className="folder-region";element.style.borderColor=region.color;
      const label=document.createElement("button");label.className="folder-label";
      label.textContent=info.dateFilter?.enabled || info.searchActive ? region.label : `${region.label} · ${region.count.toLocaleString(locale)}`;
      label.title=region.path;
      label.onclick=()=>{
        const rect=viewer.viewport.imageToViewportRectangle((region.x-info.offsetX)*info.nativeScale,
          (region.y-info.offsetY)*info.nativeScale,region.width*info.nativeScale,region.height*info.nativeScale);
        viewer.viewport.fitBounds(rect);
      };
      element.append(label);return element;
    });
    byId("folder-layer").replaceChildren(...elements);
    positionFolderLabels();
  } catch(error) {
    if(error.name!=="AbortError") byId("notice").textContent=error.message;
  }
}

function positionFolderLabels() {
  if(!viewer || info?.view!=="folders") return;
  const elements=byId("folder-layer").children;
  const center=viewer.viewport.viewportToImageCoordinates(viewer.viewport.getCenter());
  const wx=center.x/info.nativeScale+info.offsetX,wy=center.y/info.nativeScale+info.offsetY;
  let breadcrumb=null;
  folderRegions.forEach((region,index)=>{
    const a=viewer.viewport.pixelFromPoint(viewer.viewport.imageToViewportCoordinates(
      (region.x-info.offsetX)*info.nativeScale,(region.y-info.offsetY)*info.nativeScale),true);
    const b=viewer.viewport.pixelFromPoint(viewer.viewport.imageToViewportCoordinates(
      (region.x+region.width-info.offsetX)*info.nativeScale,(region.y+region.height-info.offsetY)*info.nativeScale),true);
    const element=elements[index];if(!element) return;
    element.style.transform=`translate(${a.x}px,${a.y}px)`;
    element.style.width=`${Math.max(0,b.x-a.x)}px`;element.style.height=`${Math.max(0,b.y-a.y)}px`;
    if(wx>=region.x && wx<=region.x+region.width && wy>=region.y && wy<=region.y+region.height &&
       (!breadcrumb || region.depth>breadcrumb.depth)) breadcrumb=region;
  });
  byId("folder-path").textContent=breadcrumb ? breadcrumb.path : tr("Ordnerübersicht");
}
byId("in").onclick = () => viewer && viewer.viewport.zoomBy(1.6);
byId("out").onclick = () => viewer && viewer.viewport.zoomBy(1/1.6);
byId("home").onclick = () => viewer && viewer.viewport.goHome();
function panAtlas(dx,dy,fast=false) {
  if(!viewer || !viewer.world.getItemCount()) return false;
  const distance=fast ? 240 : 80;
  const delta=viewer.viewport.deltaPointsFromPixels(new OpenSeadragon.Point(dx*distance,dy*distance),true);
  viewer.viewport.panBy(delta);
  viewer.viewport.applyConstraints();
  return true;
}
function handleAtlasKey(event) {
  if(event.ctrlKey || event.altKey || event.metaKey) return false;
  if(bridge && (event.key==="F11" || (event.key==="Escape" && document.body.dataset.fullscreen==="true"))) {
    if(event.key==="F11") bridge.toggleFullscreen(); else bridge.exitFullscreen();
    event.preventDefault?.();event.stopImmediatePropagation?.();
    return true;
  }
  if(!viewer) return false;
  const target=event.target;
  if(target?.isContentEditable || ["INPUT","TEXTAREA","SELECT"].includes(target?.tagName)) return false;
  const directions={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};
  let handled=true;
  if(directions[event.key]) panAtlas(...directions[event.key],!!event.shiftKey);
  else if(["+","="].includes(event.key)) viewer.viewport.zoomBy(1.4);
  else if(event.key==="-") viewer.viewport.zoomBy(1/1.4);
  else if(event.key==="Home") viewer.viewport.goHome();
  else handled=false;
  if(handled) {
    event.preventDefault?.();event.stopImmediatePropagation?.();
  }
  return handled;
}
// Capture before OpenSeadragon's default handler to avoid double movement.
document.addEventListener("keydown",handleAtlasKey,true);
window.panAtlas=panAtlas;
window.setAtlasSearchFilter = (key,reload=true) => {
  if(key===searchFilterKey) return;
  searchFilterKey=key;
  if(reload) reloadAtlas();
};
window.focusAtlasBounds = bounds => {
  if (!info || bounds.length !== 4 || !bounds.every(Number.isFinite)) return false;
  const [x0,y0,x1,y1] = bounds;
  if (x1 <= x0 || y1 <= y0) return false;
  // Search spans the complete catalogue. Reveal a selected hit even when a
  // capture-time filter previously hid it; geometry stays unchanged.
  if (timelineFilter.enabled) {
    pendingSearchBounds=bounds;
    timelineFilter.enabled = false;
    updateTimelineFields();
    clearTimeout(timelineTimer);
    bridge?.setTimelineFilter(JSON.stringify(timelineFilter));
    reloadAtlas();
    return true;
  }
  if (!viewer || !viewer.world.getItemCount()) return false;
  const rect = viewer.viewport.imageToViewportRectangle((x0-info.offsetX)*info.nativeScale,
    (y0-info.offsetY)*info.nativeScale,(x1-x0)*info.nativeScale,(y1-y0)*info.nativeScale);
  viewer.viewport.fitBounds(rect);
  return true;
};
window.handleAtlasKey=handleAtlasKey;
window.reloadAtlas = reloadAtlas;
window.setAtlasView=view=>reloadAtlas(view);
reloadAtlas();
