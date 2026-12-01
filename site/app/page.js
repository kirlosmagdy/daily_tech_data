import fs from "fs";
import path from "path";
import FeedClient from "./FeedClient";

// Read and parse a required JSON file; fail the build if missing or invalid.
function readRequiredJson(filename, expectedShape) {
  const filePath = path.join(process.cwd(), "data", filename);
  if (!fs.existsSync(filePath)) {
    throw new Error(`Missing required data file: ${filename} (expected at ${filePath})`);
  }
  let data;
  try {
    data = JSON.parse(fs.readFileSync(filePath, "utf-8"));
  } catch (err) {
    throw new Error(`Invalid JSON in ${filename}: ${err.message}`);
  }
  if (expectedShape === "array" && !Array.isArray(data)) {
    throw new Error(`Invalid shape in ${filename}: expected array`);
  }
  if (
    expectedShape === "object" &&
    (Array.isArray(data) || data === null || typeof data !== "object")
  ) {
    throw new Error(`Invalid shape in ${filename}: expected object`);
  }
  return data;
}

// Render the single-page feed from build-time static data.
export default function HomePage() {
  const items = readRequiredJson("today.json", "array");
  const sources = readRequiredJson("sources.json", "array");
  const meta = readRequiredJson("meta.json", "object");

  return <FeedClient items={items} sources={sources} meta={meta} />;
}