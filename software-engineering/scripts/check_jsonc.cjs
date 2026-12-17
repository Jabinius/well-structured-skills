// Read-only JSONC validation; keep comments and original token spelling intact.
const fs = require('node:fs');
let jsonc;
try {
  jsonc = require('jsonc-parser');
} catch (error) {
  process.stderr.write('缺少 jsonc-parser；请在 Skill 的 scripts 目录执行 npm ci --ignore-scripts。\n');
  process.exit(2);
}

const blocks = JSON.parse(fs.readFileSync(0, 'utf8'));
const results = blocks.map((content) => {
  const errors = [];
  const value = jsonc.parse(content, errors, { allowTrailingComma: true, disallowComments: false });
  if (errors.length) {
    const error = errors[0];
    return { error: jsonc.printParseErrorCode(error.error), line: content.slice(0, error.offset).split('\n').length };
  }
  const edits = jsonc.format(content, undefined, {
    tabSize: 2, insertSpaces: true, keepLines: false, eol: '\n',
  });
  return { formatted: jsonc.applyEdits(content, edits), messageType: value?.type };
});
process.stdout.write(JSON.stringify(results));
