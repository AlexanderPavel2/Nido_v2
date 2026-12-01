"use strict";

// Nido · Dashboard energético. Todas las consultas pertenecen a la sesión activa.
const $ = id => document.getElementById(id);
const labels = {hoy:"Consumo de hoy", semana:"Consumo semanal", mes:"Consumo mensual"};
const meta = {
  aire_acondicionado: {name:"Aire acondicionado", icon:"snow", color:"#76604A"},
  ventilador: {name:"Ventilador", icon:"fan", color:"#68745C"},
  luz_habitacion: {name:"Luz de habitación", icon:"bulb", color:"#C29B55"},
  luz_sala: {name:"Luz de sala", icon:"bulb", color:"#A7AE98"},
  puerta_principal: {name:"Puerta principal", icon:"door", color:"#939BA1"}
};
let periodo = "mes", busy = false, cuenta = null, lastBudget = null;
const val = n => typeof n === "number" && Number.isFinite(n);
const fmt = (n,d=2) => val(n) ? n.toLocaleString("es-PE", {minimumFractionDigits:d, maximumFractionDigits:d}) : "—";
const money = n => val(n) ? `S/ ${fmt(n)}` : "—";
const energy = n => val(n) ? `${fmt(n,3)} kWh` : "—";
const text = (id,value) => { $(id).textContent = value; };
const nameOf = k => meta[k]?.name || k;
const colorOf = k => meta[k]?.color || "#A49A8E";
const clamp = n => Math.max(0, Math.min(100,n));
function el(tag, cls, content) {
  const x = document.createElement(tag); if(cls) x.className = cls; if(content !== undefined) x.textContent=content; return x;
}
function svgIcon(key) {
  const ns = "http://www.w3.org/2000/svg";
  const s=document.createElementNS(ns,"svg"); s.setAttribute("class","icon"); s.setAttribute("aria-hidden","true");
  const u=document.createElementNS(ns,"use");
  const ref=["snow","fan","door"].includes(key)?`#energia-i-${key}`:`/static/assets/nido-icons.svg#i-${key||"plug"}`;
  u.setAttribute("href",ref); s.append(u); return s;
}
function status(id,message,error=false) { text(id,message); $(id).classList.toggle("en-error",error); }
function lock(value) {
  busy=value;
  document.querySelectorAll("[data-periodo],#actualizar,#btn-salir,#editar-presupuesto,#form-tarifa input,#form-tarifa button,#form-presupuesto input,#form-presupuesto button").forEach(x=>x.disabled=value);
}
async function api(path,options={}) {
  const r=await fetch(path,{...options,credentials:"same-origin",cache:"no-store",headers:{Accept:"application/json",...options.headers}});
  if(r.status===401) { $("contenido-energia").hidden=true; location.replace("/login"); throw new Error("La sesión ha expirado."); }
  const data=await r.json().catch(()=>null);
  if(!r.ok || data===null) throw new Error(typeof data?.detail==="string"?data.detail:`Error HTTP ${r.status}.`);
  return data;
}
function renderMetrics(r,c,p,t,states) {
  text("consumo-label",labels[periodo]); text("consumo-total",r.datos_disponibles?energy(r.consumo_kwh):"—");
  text("costo-total",money(r.costo_soles)); text("potencia-total",val(r.potencia_actual_w)?`${fmt(r.potencia_actual_w,0)} W`:"—");
  const comp=$("comparacion"); comp.classList.remove("en-good","en-bad");
  if(c.comparacion_disponible && val(c.variacion_pct)) {
    const v=c.variacion_pct; comp.textContent=`${v<0?"↓ ":v>0?"↑ ":""}${fmt(Math.abs(v),1)} % vs. periodo equivalente anterior`;
    comp.classList.toggle("en-good",v<0); comp.classList.toggle("en-bad",v>0);
  } else comp.textContent="Sin comparación disponible";
  text("detalle-costo",!t.configurada?"Configura tu tarifa eléctrica":r.kwh_sin_tarifa>0?`${energy(r.kwh_sin_tarifa)} sin cobertura de tarifa`:`Tarifa vigente: ${money(t.precio_kwh)} / kWh`);
  const on=states.filter(x=>x.estado?.encendido===true).length;
  text("detalle-potencia",`${on} ${on===1?"equipo encendido":"equipos encendidos"} · sin contar puerta`);
  // Ahorro comparativo valorizado a una misma tarifa vigente (no diferencia de facturas).
  text("ahorro-label","Ahorro estimado"); text("ahorro-total","—"); text("detalle-ahorro","Sin comparación suficiente o tarifa vigente");
  if(c.comparacion_disponible && val(c.consumo_actual_kwh) && val(c.consumo_anterior_kwh) && t.configurada && val(t.precio_kwh)) {
    const ahorro=(c.consumo_anterior_kwh-c.consumo_actual_kwh)*t.precio_kwh;
    text("ahorro-label",ahorro<0?"Gasto adicional estimado":"Ahorro estimado"); text("ahorro-total",money(Math.abs(ahorro))); text("detalle-ahorro","Diferencia de consumo × tarifa vigente");
  }
  text("proyeccion-total",p.proyeccion_disponible?(val(p.costo_proyectado_soles)?money(p.costo_proyectado_soles):energy(p.consumo_proyectado_kwh)):"—");
  text("detalle-proyeccion",p.proyeccion_disponible?`${energy(p.consumo_proyectado_kwh)} proyectados · promedio observado`:"Se requieren al menos 24 horas de registro.");
  text("detalle-registro",val(r.inicio_registro_ms)?`Registro energético iniciado: ${new Date(r.inicio_registro_ms).toLocaleString("es-PE",{timeZone:"America/Lima",dateStyle:"short",timeStyle:"short"})}.`:"Todavía no hay registros energéticos.");
}
function renderChart(h,r) {
  const target=$("grafico-historial"); target.replaceChildren();
  const data=h.historial||[]; const available=data.filter(x=>x.datos_disponibles && val(x.consumo_kwh));
  text("chart-total",r.datos_disponibles?energy(r.consumo_kwh):"—");
  text("chart-sub",periodo==="hoy"?"Energía acumulada por hora":"Energía acumulada por día"); text("peak","Sin registros");
  if(!available.length) {target.append(el("p","en-muted","Aún no hay registros para este periodo."));target.setAttribute("aria-label","Sin registros");return;}
  const peak=available.reduce((a,b)=>b.consumo_kwh>a.consumo_kwh?b:a); const max=peak.consumo_kwh;
  text("peak",`Mayor consumo: ${peak.etiqueta}`);
  const magnitude=max>0?10**Math.floor(Math.log10(max/4)):1;
  const step=Math.ceil((max/4||1)/magnitude)*magnitude; const ymax=step*4;
  const ns="http://www.w3.org/2000/svg", W=Math.max(680,data.length*42+64), H=236, L=51,R=14,T=20,B=32, ph=H-T-B, slot=(W-L-R)/data.length;
  const svg=document.createElementNS(ns,"svg"); svg.setAttribute("viewBox",`0 0 ${W} ${H}`); svg.setAttribute("aria-hidden","true"); svg.style.minWidth=`${Math.max(300,W*.72)}px`;
  function add(tag,attrs,content,parent=svg) {const node=document.createElementNS(ns,tag); Object.entries(attrs).forEach(([k,v])=>node.setAttribute(k,String(v))); if(content!==undefined)node.textContent=content;parent.append(node);return node;}
  add("text",{x:5,y:11,fill:"#6F6659","font-size":10},"kWh");
  for(let i=0;i<=4;i++){const v=i*step,y=T+ph*(1-i/4);add("line",{x1:L,x2:W-R,y1:y,y2:y,stroke:"#DED8CD","stroke-dasharray":i?"3 4":"0"});add("text",{x:L-7,y:y+4,"text-anchor":"end",fill:"#6F6659","font-size":10},Number(v.toPrecision(3)).toString());}
  data.forEach((row,i)=>{const x=L+slot*(i+.5);const valid=row.datos_disponibles&&val(row.consumo_kwh);const bh=valid?row.consumo_kwh/ymax*ph:0;
    if(valid){const bar=add("rect",{x:x-Math.min(24,slot*.31),y:T+ph-bh,width:Math.min(48,slot*.62),height:Math.max(bh,1),rx:4,fill:row===peak?"#76604A":"#A7AE98"});add("title",{},`${row.etiqueta}: ${energy(row.consumo_kwh)}`,bar);if(data.length<=12)add("text",{x,y:Math.max(11,T+ph-bh-7),"text-anchor":"middle",fill:"#76604A","font-size":10},fmt(row.consumo_kwh,2));}
    else add("text",{x,y:T+ph-7,"text-anchor":"middle",fill:"#81786C","font-size":11},"—");
    add("text",{x,y:H-9,"text-anchor":"middle",fill:"#6F6659","font-size":10},row.etiqueta);
  });
  target.append(svg);target.setAttribute("aria-label",data.map(x=>`${x.etiqueta}: ${x.datos_disponibles?energy(x.consumo_kwh):"sin registros"}`).join("; "));
}
function deviceState(k,state,power) {
  if(!state) return {label:"Sin datos",off:true};
  if(k==="puerta_principal") return {label:val(power)&&power>2?"Movimiento":state.abierta?"Abierta":"Cerrada",off:!(val(power)&&power>2)};
  if(typeof state.encendido!=="boolean")return {label:"Sin datos",off:true};
  if(!state.encendido)return {label:"Apagado",off:true};
  return {label:k==="ventilador"?`Nivel ${state.velocidad}`:k==="aire_acondicionado"?`${state.temperatura} °C`:"Encendido",off:false};
}
function renderDevices(r,states) {
  const ds=r.por_dispositivo||[], byKey=new Map(states.map(d=>[d.clave,d])); const legend=$("lista-dispositivos"),tbody=$("devices");legend.replaceChildren();tbody.replaceChildren();
  text("donut-total",r.datos_disponibles?fmt(r.consumo_kwh,3):"—");text("device-count",`${ds.length} dispositivos`);
  let acc=0;const slices=[];const accessible=[];
  for(const d of ds) {
    const k=d.dispositivo, color=colorOf(k), name=nameOf(k), current=byKey.get(k), pct=val(d.participacion_pct)?clamp(d.participacion_pct):0;
    const row=el("div","en-legend-row"),dot=el("i","en-dot");dot.style.background=color;row.append(dot,el("span","",name),el("strong","",d.intervalos>0?`${fmt(pct,1)} %`:"—"));legend.append(row);
    if(pct>0){const end=Math.min(100,acc+pct);if(end>acc)slices.push(`${color} ${acc}% ${end}%`);acc=end;}accessible.push(`${name}: ${d.intervalos>0?fmt(pct,1)+"%":"sin registros"}`);
    const tr=el("tr"),td=el("td"),id=el("div","en-device-name"),tile=el("span","en-icon"),desc=el("div");tile.append(svgIcon(meta[k]?.icon||"plug"));desc.append(el("strong","",name),el("small","",current?.habitacion||`Ambiente ${d.id_habitacion??"—"}`));id.append(tile,desc);td.append(id);
    const st=deviceState(k,current?.estado,d.potencia_actual_w),stateTd=el("td"),state=el("span",`en-device-state${st.off?" off":""}`);state.append(el("i","en-dot"),document.createTextNode(st.label));stateTd.append(state);
    tr.append(td,stateTd,el("td","",val(d.potencia_actual_w)?`${fmt(d.potencia_actual_w,0)} W`:"—"),el("td","",d.intervalos>0?energy(d.consumo_kwh):"—"),el("td","",money(d.costo_soles)));tbody.append(tr);
  }
  if(acc<100)slices.push(`#E8E0D3 ${acc}% 100%`);
  $("grafico-dispositivos").style.background=`conic-gradient(${slices.join(",")})`;
  $("grafico-dispositivos").setAttribute("aria-label",accessible.join("; ")||"Sin dispositivos");
  if(!ds.length){legend.append(el("p","en-muted","No hay dispositivos registrados."));const tr=el("tr"),td=el("td","en-muted","No hay dispositivos registrados.");td.colSpan=5;tr.append(td);tbody.append(tr);}
  const rooms=new Map();for(const d of ds){const room=byKey.get(d.dispositivo)?.habitacion;if(room)rooms.set(d.id_habitacion,room);}
  const roomList=$("lista-ambientes");roomList.replaceChildren();
  for(const a of [...(r.por_habitacion||[])].sort((a,b)=>b.consumo_kwh-a.consumo_kwh)){
    const row=el("div"),head=el("div","en-room-head"),progress=el("div","en-progress"),bar=el("div");head.append(el("span","",rooms.get(a.id_habitacion)||`Ambiente ${a.id_habitacion}`),el("strong","",a.intervalos>0?energy(a.consumo_kwh):"—"));bar.style.width=`${clamp(a.participacion_pct||0)}%`;progress.append(bar);row.append(head,progress);roomList.append(row);
  }
  if(!roomList.children.length)roomList.append(el("p","en-muted","No hay ambientes registrados."));
}
function recommend(r,t) {
  const top=(r.por_dispositivo||[]).filter(x=>x.intervalos>0&&x.consumo_kwh>0).sort((a,b)=>b.consumo_kwh-a.consumo_kwh)[0];
  text("potential","—");text("potential-note","Ahorro potencial, no garantizado.");
  if(!top){text("recommendation","Aún no hay consumo registrado suficiente para identificar el equipo de mayor consumo.");return;}
  const k=top.dispositivo;const label=nameOf(k);const share=fmt(top.participacion_pct,1);
  if(k==="puerta_principal"){text("recommendation",`${label} representa el ${share}% de la energía registrada. Evita movimientos innecesarios, sin comprometer la seguridad del hogar.`);return;}
  text("recommendation",`${label} representa el ${share}% del consumo del periodo. Si no lo necesitas, reducir su uso una hora al día podría ahorrar energía.`);
  // Escenario basado en potencia instantánea registrada, descontando el reposo del AC.
  const standby=k==="aire_acondicionado"?2:0;
  const power=top.potencia_actual_w;
  if(!val(power)||power<=standby){text("potential-note","El equipo está en reposo o sin potencia disponible; no se puede estimar el ahorro de uso.");return;}
  const saved=(power-standby)*30/1000;
  text("potential",t.configurada&&val(t.precio_kwh)?money(saved*t.precio_kwh):energy(saved));
  text("potential-note",`Escenario de 30 días: 1 h menos al día a ${fmt(power-standby,0)} W evitados${t.configurada?", con la tarifa vigente":"; sin tarifa configurada"}.`);
}
function renderBudget(b) {
  lastBudget=b; text("gasto-presupuesto",money(b.gasto_soles));text("limite-presupuesto",b.configurado?`de ${money(b.limite_soles)}`:"Sin configurar");
  const p=b.porcentaje_utilizado,progress=$("progreso-presupuesto"),bar=$("barra-presupuesto");
  bar.style.width=`${val(p)?clamp(p):0}%`;bar.style.background=val(p)&&p>=100?"var(--danger)":val(p)&&p>=80?"var(--warn)":"var(--green)";
  if(val(p)){progress.setAttribute("aria-valuenow",String(clamp(p)));progress.setAttribute("aria-valuetext",`${fmt(p,1)}% utilizado`);}else{progress.removeAttribute("aria-valuenow");progress.setAttribute("aria-valuetext","Sin datos suficientes");}
  text("porcentaje-presupuesto",val(p)?`${fmt(p,1)} % utilizado`:"—");text("restante-presupuesto",val(b.restante_soles)?`${money(Math.abs(b.restante_soles))} ${b.restante_soles<0?"de exceso":"disponibles"}`:"—");
  text("estado-presupuesto",({sin_configurar:"Establece tu presupuesto mensual.",sin_datos:"Falta tarifa o registro de consumo.",normal:"Tu gasto está dentro del presupuesto.",advertencia:"Te acercas al límite mensual.",limite_alcanzado:"Has alcanzado el límite mensual."})[b.estado]||"Sin datos");
  if($("form-presupuesto").hidden) $("presupuesto").value=b.configurado?b.limite_soles:"";
}
function renderTariff(t) {
  $("precio-kwh").value=t.configurada?t.precio_kwh:"";$("opcion-retroactiva").hidden=t.configurada;$("aplicar-inicio").checked=false;
  text("tarifa-vigente",t.configurada?`Tarifa vigente: S/ ${fmt(t.precio_kwh,4)} por kWh`:"Todavía no tienes una tarifa configurada.");
}
async function load() {
  if(busy)return;lock(true);status("estado-carga","Actualizando información energética...");
  try {
    const q=`?periodo=${periodo}`;
    const [a,r,h,c,p,t,b,d]=await Promise.all([api("/auth/estado"),api("/energia/resumen"+q),api("/energia/historial"+q),api("/energia/comparacion"+q),api("/energia/proyeccion"),api("/energia/tarifa"),api("/energia/presupuesto"),api("/dispositivos")]);
    if(a.id_apartamento!==r.id_apartamento||a.id_apartamento!==d.id_apartamento)throw new Error("La sesión cambió. Recarga la página.");
    cuenta=a;text("usuario-actual",a.usuario||"Mi hogar");text("apartamento",`Apartamento ${a.id_apartamento}`);
    const states=d.dispositivos||[];renderMetrics(r,c,p,t,states);renderChart(h,r);renderDevices(r,states);renderBudget(b);renderTariff(t);recommend(r,t);
    $("contenido-energia").hidden=false;status("estado-carga",`Última actualización: ${new Date().toLocaleTimeString("es-PE",{timeZone:"America/Lima"})} · Consumo estimado`);
  }catch(e){$("contenido-energia").hidden=true;status("estado-carga",`No se pudo cargar el dashboard: ${e.message}`,true);}finally{lock(false);}
}
function toggleBudget(open) {
  $("form-presupuesto").hidden=!open;$("editar-presupuesto").setAttribute("aria-expanded",String(open));text("editar-presupuesto",open?"Cancelar":"Editar");
  if(open){$("presupuesto").value=lastBudget?.configurado?lastBudget.limite_soles:"";$("presupuesto").focus();}
}
async function save(path,payload,messageId,success) {
  if(busy)return;lock(true);status(messageId,"Guardando...");let saved=false;
  try{await api(path,{method:"PUT",headers:{"Content-Type":"application/json","X-Nido-Request":"frontend"},body:JSON.stringify(payload)});status(messageId,success);saved=true;if(path.endsWith("presupuesto"))toggleBudget(false);}
  catch(e){status(messageId,e.message,true);}finally{lock(false);}
  if(saved)await load();
}
document.querySelectorAll("[data-periodo]").forEach(btn=>btn.addEventListener("click",()=>{if(busy)return;periodo=btn.dataset.periodo;document.querySelectorAll("[data-periodo]").forEach(b=>{b.classList.toggle("is-active",b===btn);b.setAttribute("aria-pressed",String(b===btn));});load();}));
$("actualizar").addEventListener("click",load);
$("editar-presupuesto").addEventListener("click",()=>toggleBudget($("form-presupuesto").hidden));
$("form-presupuesto").addEventListener("submit",e=>{e.preventDefault();const limite=Number($("presupuesto").value);if(!val(limite)||limite<=0||limite>1000000)return status("mensaje-presupuesto","Introduce un presupuesto válido.",true);save("/energia/presupuesto",{limite_soles:limite},"mensaje-presupuesto","Presupuesto guardado correctamente.");});
$("form-tarifa").addEventListener("submit",e=>{e.preventDefault();const precio=Number($("precio-kwh").value);if(!val(precio)||precio<=0||precio>100)return status("estado-tarifa","Introduce una tarifa válida.",true);save("/energia/tarifa",{precio_kwh:precio,aplicar_desde_inicio:!$("opcion-retroactiva").hidden&&$("aplicar-inicio").checked},"estado-tarifa","Tarifa guardada correctamente.");});
$("btn-salir").addEventListener("click",async()=>{if(busy)return;lock(true);try{await api("/auth/salir",{method:"POST",headers:{"X-Nido-Request":"frontend"}});if(cuenta){const id=`${cuenta.id_apartamento}_${cuenta.usuario}`;try{sessionStorage.removeItem(`nido2_sesion_${id}`);sessionStorage.removeItem(`nido2_mensajes_${id}`);}catch{}}location.replace("/login");}catch(e){status("estado-carga",e.message,true);}finally{lock(false);}});
load();
