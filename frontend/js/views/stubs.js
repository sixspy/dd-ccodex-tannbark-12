const ViewStubs = {
  emits: ["msg"],
  data() {
    return { ph: null, temp: null, vatCode: "V-东-01" };
  },
  async mounted() {
    await this.reload();
  },
  methods: {
    async reload() {
      try {
        const [p, t] = await Promise.all([BarkApi.stubsPh(), BarkApi.stubsTemp(this.vatCode)]);
        this.ph = p;
        this.temp = t;
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async probeTemp() {
      try {
        this.temp = await BarkApi.stubsTemp(this.vatCode);
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h3>外置浸酸 pH 计（空桩）</h3>
      <p v-if="ph">状态：{{ ph.meta.status }} — {{ ph.meta.note }}</p>
      <p class="msg" v-if="ph && ph.live">{{ ph.live.error }}</p>
    </div>
    <div class="panel">
      <h3>鞣槽浴温探头（空桩）</h3>
      <p v-if="temp">状态：{{ temp.meta.status }} — {{ temp.meta.note }}</p>
      <div class="row">
        <label>槽号<input v-model="vatCode"/></label>
        <button class="btn" @click="probeTemp">试探读取</button>
      </div>
      <p class="msg" v-if="temp && temp.live">{{ temp.live.error }}</p>
    </div>
  </div>
  `,
};