const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');

require.extensions['.ts'] = require.extensions['.tsx'] = (module, filename) => {
  const output = ts.transpileModule(fs.readFileSync(filename, 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, jsx: ts.JsxEmit.ReactJSX },
  });
  module._compile(output.outputText, filename);
};

test('a source excerpt remains visibly labelled as unavailable AI teaching', () => {
  const { TurnCard } = require(path.resolve(__dirname, '../src/components/learner/screens/learn/TurnCard.tsx'));
  const content = 'AI explanation is unavailable for Keys. This is a source excerpt, not a generated lesson.\n\nA primary key identifies one row.';
  const rendered = renderToStaticMarkup(React.createElement(TurnCard, {
    entry: { id: 'source-example', who: 'ovael', text: content }, isCopied: false, onCopy() {},
  }));
  assert.ok(rendered.includes('AI explanation is unavailable'));
  assert.ok(rendered.includes('not a generated lesson'));
  assert.ok(rendered.includes('A primary key identifies one row.'));
});
