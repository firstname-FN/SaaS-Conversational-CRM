import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

// Pin exactly this public build, never crawl the output directory or runtime URLs.
export default {
  plugins: [
    {
      name: "omniflow-public-shell",
      apply: "build",
      writeBundle({ dir }, bundle) {
        const files = ["index.html", "manifest.webmanifest", "icon-192.png", "icon-512.png"];
        for (const ext of ["js", "css"]) {
          const assets = Object.keys(bundle).filter(
            (path) => /^assets\/index-[\w-]+\.(js|css)$/.test(path) && path.endsWith("." + ext),
          );
          if (assets.length !== 1) throw Error("Expected one workspace " + ext);
          files.push(assets[0]);
        }
        const shell = files.map((path) => [
          path === "index.html" ? "/" : "/" + path,
          "sha256-" +
            createHash("sha256")
              .update(readFileSync(join(dir, path)))
              .digest("base64"),
        ]);
        const worker = readFileSync("src/shell-worker.js", "utf8");
        const revision = createHash("sha256").update(worker).update(JSON.stringify(shell)).digest("hex");
        writeFileSync(
          join(dir, "sw.js"),
          `const revision = '${revision}';\nconst shell = ${JSON.stringify(shell)};\n${worker}`,
        );
      },
    },
  ],
};
