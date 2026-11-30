// Stands in for actions/deploy-pages@v5 in the harness's publish-deploy-retry
// job (#359). deploy-pages sets page_url as soon as it has created a
// deployment, and only then polls it (src/index.js), so a call that fails
// before creating one, such as an artifact lookup that misses, leaves page_url
// unset, and one that fails later has it set. Each call does what the next word
// of $PAGES_STAND_IN/plan says:
//   miss          fails before creating a deployment: page_url unset
//   created-fail  creates a deployment that fails: page_url set, then fails
//   ok            succeeds: page_url set
// and appends "<milliseconds since the epoch> <artifact_name> <word>" to
// $PAGES_STAND_IN/calls, so the job can count the calls, time the waits
// between them, and see the name each was given. No dependencies: it writes the
// output file itself, as @actions/core does.
const fs = require('fs')
const path = require('path')

const dir = process.env.PAGES_STAND_IN
if (!dir) {
  console.log('::error::deploy-pages stand-in: PAGES_STAND_IN is not set')
  process.exit(1)
}
const callsFile = path.join(dir, 'calls')
const plan = fs.readFileSync(path.join(dir, 'plan'), 'utf8').split(/\s+/).filter(Boolean)
const done = fs.existsSync(callsFile) ? fs.readFileSync(callsFile, 'utf8').split('\n').filter(Boolean).length : 0
const attempt = done + 1
const word = plan[done] || 'none'
const name = process.env.INPUT_ARTIFACT_NAME || 'github-pages'
fs.appendFileSync(callsFile, `${Date.now()} ${name} ${word}\n`)

const url = `https://stand-in.example/attempt-${attempt}/`
const setOutput = (key, value) => fs.appendFileSync(process.env.GITHUB_OUTPUT, `${key}=${value}\n`)
// Plain lines, not ::error:: annotations: the action under test makes its own.
switch (word) {
  case 'ok':
    setOutput('page_url', url)
    console.log(`stand-in, attempt ${attempt}: deployed "${name}" to ${url}`)
    break
  case 'created-fail':
    setOutput('page_url', url)
    console.log(`stand-in, attempt ${attempt}: created a deployment of "${name}", which failed`)
    process.exitCode = 1
    break
  case 'miss':
    console.log(`stand-in, attempt ${attempt}: No artifacts named "${name}" were found for this workflow run`)
    process.exitCode = 1
    break
  default:
    console.log(`stand-in, attempt ${attempt}: the plan [${plan.join(' ')}] has no word for this call`)
    process.exitCode = 1
}
