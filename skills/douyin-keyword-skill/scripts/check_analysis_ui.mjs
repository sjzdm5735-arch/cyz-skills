// Executes the actual generated inline script with a minimal DOM, not a visual test.
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const page=fs.readFileSync(process.argv[2],'utf8');
const payload=page.match(/<script id="projectData" type="application\/json">([\s\S]*?)<\/script>/)[1];
const js=page.match(/<script>([\s\S]*?)<\/script><\/body>/)[1];
class E{constructor(){this.children=[];this.value='';this.classList={toggle(){},add(){},remove(){}};this.dataset={}}
append(...v){const first=!this.children.length;this.children.push(...v);if(first&&v[0]?.value!==undefined)this.value=v[0].value}
replaceChildren(...v){this.children=v;this.value=''} get options(){return this.children}setAttribute(){}getBoundingClientRect(){return {width:0,height:0}}}
const nodes=new Map();const get=id=>{if(!nodes.has(id))nodes.set(id,new E());return nodes.get(id)};
get('projectData').textContent=payload;
const c={document:{getElementById:get,createElement:()=>new E(),querySelector:()=>get('h1'),querySelectorAll:()=>[]},requestAnimationFrame:f=>f(),ResizeObserver:class{observe(){}},devicePixelRatio:1};vm.createContext(c);vm.runInContext(js,c);
const model=JSON.parse(payload);
for(const root of Object.keys(model.roots)){get('root').value=root;get('root').onchange();const a=model.roots[root].analysis;assert.equal(get('analysisCards').children.length,a.groups.length+(a.interpretation||[]).length);assert.equal(get('analysisTable').children[0].children.length,a.items.length+1);assert.ok(get('analysisStatus').textContent.includes('AI初步解读'));const texts=get('analysisCards').children.map(e=>e.children[0].textContent);assert.ok(texts.every(t=>t.startsWith(root+' · ')))}
get('batch').value=model.batches[0].id;get('batch').onchange();assert.ok(get('analysisTable').children[0].children.length>1);
console.log('PASS: actual report script, automatic analysis cards/table, root and batch isolation (mock DOM, not visual QA)');
