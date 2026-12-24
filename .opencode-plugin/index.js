// OpenCode plugin entrypoint: registers the bundled skill in place, so its
// templates/ and scripts/ resolve beside SKILL.md. No dependencies or build.
import { readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"

const path = fileURLToPath(new URL("../skills/agentsync/SKILL.md", import.meta.url))

export default {
  id: "agentsync",
  async setup(ctx) {
    const [, frontmatter, content] = readFileSync(path, "utf8").match(/^---\n([\s\S]*?)\n---\n([\s\S]*)$/)
    const description = frontmatter.match(/^description: (.*)$/m)[1]
    await ctx.skill.transform((editor) => {
      editor.add({ id: "agentsync", name: "agentsync", description, path, content })
    })
  },
}
