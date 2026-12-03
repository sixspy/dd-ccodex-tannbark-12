const ViewPickle = {
  props: { canWrite: Boolean },
  emits: ["msg"],
  data() {
    return {
      runs: [],
      pools: [],
      openForm: { run_code: "", pool_id: null, target_ph: 2.75 },
      readForm: { run_id: null, ph_value: 2.8, acid_pct: 1.2 },
    };
  },
  async mounted() {
    await this.reload();
  },
  methods: {
    async reload() {
      try {
        const [r, p] = await Promise.all([BarkApi.pickleRuns(), BarkApi.pools()]);
        this.runs = r.items || [];
        this.pools = (p.items || []).filter((x) => x.status === "浸泡中");
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async openRun() {
      try {
        await BarkApi.pickleOpen({
          ...this.openForm,
          pool_id: Number(this.openForm.pool_id),
          target_ph: Number(this.openForm.target_ph),
        });
        this.$emit("msg", "浸酸场次已开");
        await this.reload();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async addReading() {
      try {
        await BarkApi.pickleReading(Number(this.readForm.run_id), {
          ph_value: Number(this.readForm.ph_value),
          acid_pct: Number(this.readForm.acid_pct),
        });
        this.$emit("msg", "测值已记");
        await this.reload();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async closeRun(id) {
      try {
        await BarkApi.pickleClose(id);
        this.$emit("msg", "浸酸已结场");
        await this.reload();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h3>浸酸场次</h3>
      <table class="data">
        <thead><tr><th>场次号</th><th>入池单</th><th>目标pH</th><th>状态</th><th>已结</th><th></th></tr></thead>
        <tbody>
          <tr v-for="r in runs" :key="r.id">
            <td>{{ r.run_code }}</td><td>{{ r.entry_code }}</td><td>{{ r.target_ph }}</td>
            <td>{{ r.status }}</td>
            <td><span class="tag" :class="r.closed?'ok':'wait'">{{ r.closed?'是':'否' }}</span></td>
            <td><button class="btn" v-if="canWrite && !r.closed" @click="closeRun(r.id)">结场</button></td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="panel" v-if="canWrite">
      <h3>开浸酸测值</h3>
      <div class="row">
        <label>场次号<input v-model="openForm.run_code"/></label>
        <label>入池<select v-model="openForm.pool_id"><option :value="null">选择</option>
          <option v-for="p in pools" :key="p.id" :value="p.id">{{ p.entry_code }}</option></select></label>
        <label>目标pH<input type="number" step="0.01" v-model.number="openForm.target_ph"/></label>
        <button class="btn" @click="openRun">开场</button>
      </div>
    </div>
    <div class="panel" v-if="canWrite">
      <h3>记浸酸读数</h3>
      <div class="row">
        <label>场次<select v-model="readForm.run_id"><option :value="null">选择未结</option>
          <option v-for="r in runs.filter(x=>!x.closed)" :key="r.id" :value="r.id">{{ r.run_code }}</option></select></label>
        <label>pH<input type="number" step="0.01" v-model.number="readForm.ph_value"/></label>
        <label>酸%<input type="number" step="0.1" v-model.number="readForm.acid_pct"/></label>
        <button class="btn" @click="addReading">保存测值</button>
      </div>
      <p style="font-size:0.78rem;color:#8a9468">须至少两条测值且平均 pH 贴近目标方可结场；外置 pH 计见空桩页。</p>
    </div>
  </div>
  `,
};