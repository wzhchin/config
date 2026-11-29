dsh plugin --profile web add \
  dsh-cost-meter dsh-context dsh-free-search dsh-genui dsh-agent-compare \
  @nanmicoder/dsh-agent-teams dsh-mnemon dsh-prime-memory \
&& node -e 'const b=JSON.parse(require("fs").readFileSync(require("os").homedir()+"/.dsh/profiles/web/package.json","utf8")).dsh.profile.bundles;console.log(b.join("\n"));console.log("\nenabled user bundles:",b.length-2)'
