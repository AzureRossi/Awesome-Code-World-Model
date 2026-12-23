import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import query from "../site/query.js";
import searchUI from "../site/search-ui.js";
import {createContext, normalizePaste} from "../frontend/query-context.js";

const load = name => JSON.parse(readFileSync(new URL(`../dist/${name}`, import.meta.url), "utf8"));
const {papers,curation} = load("papers.json");
const vocabularies = {...load("vocabularies.json"),fields:load("fields.json")};
const language=createContext(query.expression,vocabularies,query.filterDefinitions(vocabularies,papers,curation),query.structured);

test("completion is contextual and retains the suffix of a path",()=>{
  const text='any(d.accXX == "public" for d in technical_details.datasets)';
  const pos=text.indexOf("XX");
  const result=language.complete(text,pos,true);
  assert.equal(text.slice(result.from,result.to),"accXX");
  assert.ok(result.options.some(option=>option.label==="access"));
  assert.ok(!result.options.some(option=>option.label==="published"));
  assert.ok(!result.options.some(option=>option.field?.collections.length>1));
  const field=language.hover('code.linked == True',7);
  assert.equal(field.field.path,"code.linked");
  const value=language.complete('code.linked == ',15,false);
  assert.deepEqual(value.options.map(o=>o.label).sort(),["False","True"]);
  const nullable='any(m.causal ==  for m in technical_details.models)';
  const nullableValues=language.complete(nullable,nullable.indexOf(' for'),false);
  assert.deepEqual(nullableValues.options.map(o=>o.label).sort(),["False","None","True"]);

  const collection=language.complete('any(',4,false);
  assert.ok(collection.options.some(o=>o.label==="technical_details.models"&&o.collectionSnippet));
  for (const text of ["Worlds in Code","世界模型","10.1038/s41586-026-00001-3","https://arxiv.org/abs/2612.12345"]) {
    assert.equal(language.complete(text,text.length,false),null,text);
    assert.deepEqual(language.marks(text),[],text);
  }
});

test("paste only normalizes whitespace outside quoted strings",()=>{
  assert.equal(normalizePaste('track.primary == "a  b"\n  and\tcode.linked == True'),'track.primary == "a  b" and code.linked == True');
  assert.equal(normalizePaste('first\nsecond','title == "'),'first\nsecond');
  assert.equal(normalizePaste('"escaped \\" quote"\n and x'),'"escaped \\" quote" and x');
});

test("every help example is structured and returns matching real catalog results",()=>{
  for(const {query:text,candidate} of searchUI.queryExamples){
    const parsed=query.parse(text,vocabularies,papers,curation);
    assert.deepEqual(parsed.errors,[],text);
    assert.ok(parsed.ast&&!parsed.terms.length,text);
    const result=query.select(papers,vocabularies,parsed,{curation,papers});
    if(!candidate)assert.ok(result.papers.length>0,text);
  }
});

test("object queries preserve exact benchmark and dataset identities",()=>{
  const fixture=[
    {id:"a",title:"Example A",technical_details:{
      benchmarks:[{id:"drive",name:"DriveMirror"},{id:"other",name:"Other"}],
      datasets:[{id:"public",access:"public",resource:"data"},{id:"unlinked",access:"public"},{id:"private",access:"private",resource:"data"},{id:"missing"}],
    }},
    {id:"b",title:"Example B",technical_details:{benchmarks:[{id:"not-drive",name:"Other"}],datasets:[{id:"private-2",access:"private"}]}},
  ];
  function ids(entity,text){
    const parsed=query.parse(text,vocabularies,fixture);
    assert.deepEqual(parsed.errors,[]);
    return query.select(fixture,vocabularies,parsed,{entity,papers:fixture}).objects.map(object=>`${object.paper}/${object.id}`);
  }
  assert.deepEqual(ids("benchmarks",'any(b.name == "DriveMirror" for b in technical_details.benchmarks)'),["a/drive"]);
  assert.deepEqual(ids("datasets",'any(d.access == "public" and exists(d.resource) for d in technical_details.datasets)'),["a/public"]);
  assert.deepEqual(ids("datasets",'any(missing(d.access) for d in technical_details.datasets)'),["a/missing"]);
});
