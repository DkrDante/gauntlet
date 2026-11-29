// The grader's own config. Passed with --config, so the solver's vitest/vite
// config (setupFiles, globalSetup, plugins, aliases) never loads.
export default {
  test: {
    include: ["__tests__/**/*.test.js"],
    setupFiles: [],
    globalSetup: [],
    passWithNoTests: false,
    watch: false,
  },
  cacheDir: "/tmp/gauntlet-vitest-cache",
};
