// Calls the API every 10 minutes so a free Render service does not go idle.
export default {
  async scheduled(_event, env, ctx) {
    ctx.waitUntil(
      fetch(env.HEALTH_URL, { cf: { cacheTtl: 0 } }).then((res) => {
        console.log(`keepalive ${res.status}`);
      }),
    );
  },
};
