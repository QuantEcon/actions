// Stands in for actions/deploy-pages@v5 in the harness's publish-deploy-retry
// (#359) and publish-readback (#379) jobs. deploy-pages sets page_url as soon
// as it has created a deployment, and only then polls it (src/index.js), so a
// call that fails before creating one, such as an artifact lookup that misses,
// leaves page_url unset, and one that fails later has it set. Each call does
// what the next word of $PAGES_STAND_IN/plan says:
//   miss          fails before creating a deployment: page_url unset
//   created-fail  creates a deployment that fails: page_url set, then fails
//   ok            succeeds: page_url set, and the site served (below)
//   drop          succeeds, and serves nothing new, as Pages does when it
//                 drops a deploy at a commit it already serves (#379)
//   late          succeeds, and serves the site 3 s later, after this call
//                 has returned
// and appends "<milliseconds since the epoch> <artifact_name> <word>" to
// $PAGES_STAND_IN/calls, so the job can count the calls, time the waits
// between them, and see the name each was given. No dependencies: it writes the
// output file itself, as @actions/core does.
//
// Serving: with PAGES_STAND_IN_SERVE set, the site is the artifact's tar,
// extracted into that directory, which the job serves over HTTP at
// PAGES_STAND_IN_URL, the page_url then reported. The tar is
// $PAGES_STAND_IN/artifact.tar, which the upload-pages-artifact stand-in
// writes, or else $RUNNER_TEMP/artifact.tar, where the real
// upload-pages-artifact@v5 leaves the tar it uploaded. Without
// PAGES_STAND_IN_SERVE, nothing is served, and page_url is
// https://stand-in.example/attempt-<n>/.
const fs = require('fs')
const path = require('path')
const { execFileSync, spawn } = require('child_process')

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

const serve = process.env.PAGES_STAND_IN_SERVE
const url = (serve && process.env.PAGES_STAND_IN_URL) || `https://stand-in.example/attempt-${attempt}/`
const ownTar = path.join(dir, 'artifact.tar')
const tar = fs.existsSync(ownTar) ? ownTar : path.join(process.env.RUNNER_TEMP || '', 'artifact.tar')
const setOutput = (key, value) => fs.appendFileSync(process.env.GITHUB_OUTPUT, `${key}=${value}\n`)
// Plain lines, not ::error:: annotations: the action under test makes its own.
const needServe = () => {
  if (serve) return true
  console.log(`stand-in, attempt ${attempt}: "${word}" needs PAGES_STAND_IN_SERVE`)
  process.exitCode = 1
  return false
}
switch (word) {
  case 'ok':
    if (serve) {
      fs.mkdirSync(serve, { recursive: true })
      execFileSync('tar', ['-xf', tar, '-C', serve])
    }
    setOutput('page_url', url)
    console.log(`stand-in, attempt ${attempt}: deployed "${name}" to ${url}`)
    break
  case 'drop':
    if (!needServe()) break
    setOutput('page_url', url)
    console.log(`stand-in, attempt ${attempt}: reported "${name}" deployed to ${url}, and served nothing new`)
    break
  case 'late':
    if (!needServe()) break
    // Detached, so this call returns first; the runner ends it with the job.
    spawn('sh', ['-c', 'sleep 3 && mkdir -p "$1" && tar -xf "$2" -C "$1"', 'sh', serve, tar], {
      detached: true,
      stdio: 'ignore'
    }).unref()
    setOutput('page_url', url)
    console.log(`stand-in, attempt ${attempt}: deployed "${name}" to ${url}, served in 3 s`)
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
