/* Contract tests for the smoke-test fixes: open lesson, upload progress, login video. */
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const read = (file) => fs.readFileSync(path.join(__dirname, "..", "src", file), "utf8");

test("a learner can finish the open lesson to start another course", () => {
  const context = read("context/TeachingContext.tsx");
  assert.match(context, /openTextCourse\(courseId: string, options: \{ finishCurrent\?: boolean \}/);
  assert.match(context, /Finish the current lesson before opening another course\./);
  const panel = read("components/learner/screens/courses/TextCoursePanel.tsx");
  assert.match(panel, /Go to current lesson/);
  assert.match(panel, /Finish it and start this course/);
  assert.match(panel, /Confirm finish and start/);
  assert.match(panel, /openTextCourse\(course\.course_id, \{ finishCurrent \}\)/);
});

test("a long material upload explains what it is doing", () => {
  const zone = read("components/learner/screens/materials/MaterialUploadZone.tsx");
  assert.match(zone, /useElapsedSeconds/);
  assert.match(zone, /role="status" aria-live="polite"/);
  assert.match(zone, /matching them to a subject/);
});

test("the login background video is deferred and skipped on constrained devices", () => {
  const auth = read("components/auth/AuthScreen.tsx");
  assert.match(auth, /preload="none"/);
  assert.match(auth, /videoReady && !videoFailed/);
  assert.match(auth, /requestIdleCallback/);
  assert.match(auth, /saveData/);
});
