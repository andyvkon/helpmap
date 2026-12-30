/* Optional staging-only owner supplied vector style. No default-path request. */
(function(root){
  'use strict';
  const PATH='/web/helpmap/owner-dark-preview/';
  function eligible(location,theme){
    const q=new URLSearchParams(location.search);
    return location.protocol==='https:'&&location.hostname==='staging.myhelpmap.com'&&theme==='dark'&&q.getAll('owner-dark-preview').length===1&&q.get('owner-dark-preview')==='1'&&q.getAll('mapStyle').length===1&&q.get('mapStyle')==='dark';
  }
  function loader(tag,url,integrity){
    return new Promise((resolve,reject)=>{
      const node=document.createElement(tag);let timer;
      const finish=ok=>{clearTimeout(timer);node.onload=node.onerror=null;if(!ok){node.remove();reject(new Error('Owner preview asset unavailable'));}else resolve(node);};
      node.onload=()=>finish(true);node.onerror=()=>finish(false);
      if(tag==='link'){node.rel='stylesheet';node.href=url;}else{node.src=url;node.async=true;}
      if(integrity){node.integrity=integrity;node.crossOrigin='anonymous';}
      timer=setTimeout(()=>finish(false),12000);document.head.appendChild(node);
    });
  }
  function create({map,raster,mapElement,theme,location=root.location,load=loader,leaflet=root.L,renderer=()=>root.maplibregl}){
    let generation=0,stopped=false,layer=null,timer=null,attribution=false,assets=null;
    const original=raster.options.attribution;
    const current=(token)=>token===generation&&!stopped&&eligible(location,theme());
    function restore(){
      generation++;clearTimeout(timer);timer=null;
      if(!map.hasLayer(raster))raster.addTo(map);
      if(layer){const old=layer;layer=null;if(map.hasLayer(old))map.removeLayer(old);}
      if(attribution){map.attributionControl.removeAttribution(original);attribution=false;}
      delete mapElement.dataset.ownerDarkPreview;
    }
    function stop(){stopped=true;restore();}
    async function start(){
      if(!eligible(location,theme())||stopped||layer||assets)return false;
      const token=++generation;
      try{
        assets=(async()=>{
          await load('link',PATH+'maplibre-gl.css',INTEGRITY.css);
          if(!current(token))return false;
          await load('script',PATH+'maplibre-gl-csp.js',INTEGRITY.renderer);
          if(!current(token))return false;
          await load('script',PATH+'leaflet-maplibre-gl.js',INTEGRITY.adapter);
          return true;
        })();
        if(!await assets||!current(token))return false;
        const gl=renderer();if(!gl||typeof gl.setWorkerUrl!=='function'||typeof leaflet.maplibreGL!=='function')throw new Error('Renderer absent');
        if(typeof gl.supported==='function'&&!gl.supported())throw new Error('WebGL unsupported');
        gl.setWorkerUrl(PATH+'maplibre-gl-csp-worker.js');
        const pane=map.getPane('ownerDarkPreview')||map.createPane('ownerDarkPreview');
        pane.style.zIndex='199';pane.style.pointerEvents='none';
        mapElement.dataset.ownerDarkPreview='loading';
        layer=leaflet.maplibreGL({style:PATH+'style.json',pane:'ownerDarkPreview',interactive:false,
          attributionControl:false,renderWorldCopies:false,fadeDuration:0,padding:0.1,
          transformRequest(url){const u=new URL(url,location.href);if(u.origin!==location.origin&&u.origin!=='https://tiles.stadiamaps.com')throw new Error('Unexpected style origin');if(u.username||u.password||u.searchParams.has('api_key')||u.searchParams.has('key')||u.searchParams.has('access_token'))throw new Error('Unexpected style credentials');return {url:u.href,credentials:u.origin===location.origin?'same-origin':'omit'};}
        });
        // Plugin onAdd can append a pane before a WebGL constructor error.
        const onRemove=layer.onRemove;
        layer.onRemove=function(leafletMap){if(!this.getMaplibreMap()){this.getContainer()?.remove();return;}return onRemove.call(this,leafletMap);};
        layer.addTo(map);
        const vector=layer.getMaplibreMap();
        vector.on('error',()=>{if(current(token)){stopped=true;restore();}});
        vector.on('idle',()=>{
          if(!current(token)||!layer||!vector.isStyleLoaded()||!vector.areTilesLoaded())return;
          clearTimeout(timer);timer=null;
          if(!attribution){map.attributionControl.addAttribution(original);attribution=true;}
          if(map.hasLayer(raster))map.removeLayer(raster);
          mapElement.dataset.ownerDarkPreview='active';
        });
        timer=setTimeout(()=>{if(current(token)&&mapElement.dataset.ownerDarkPreview!=='active'){stopped=true;restore();}},15000);
        return true;
      }catch(_err){if(current(token)){stopped=true;restore();}return false;}
    }
    return {start,stop};
  }
  const INTEGRITY=Object.freeze({"css": "sha256-qx5w1Z7EBGW65+cDDaLzzPKBM/1QLmK9WY7vut/XpzI=", "renderer": "sha256-FKAJcD72bPOTslzuvsKi7K8p07ygkUG4EalMaLwAitE=", "adapter": "sha256-Hmz4yz61/ZCYeaob82o4P7UGyaWy27+rq85lopTdH8s="});
  root.HelpMapOwnerDarkPreview=Object.freeze({eligible,create});
})(typeof window==='undefined'?globalThis:window);
