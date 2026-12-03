const ViewGauge = {
  props: { canWrite: Boolean },
  emits: ["msg"],
  data() {
    return {
      sessions: [],
      batches: [],
      form: { session_code: "", batch_id: null, sample_no: "", thick_mm: 1.25, note: "" },
    };
  },
  async mounted() {
    await this.reload();
  },
  methods: {
    async reload() {
      try {
        const [g, b] = await Promise.all([BarkApi.gaugeList(), BarkApi.batches()]);
        this.sessions = g.items || [];
        this.batches = (b.items || []).filter((x) => x.status === "正式结批" || x.status === "临时结批");
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async record() {
      try {
        await BarkApi.gaugeRecord({
          ...this.form,
          batch_id: Number(this.form.batch_id),
          thick_mm: Number(this.form.thick_mm),
        });
        this.$emit("msg", "厚度检已记");
        await this.reload();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h3>厚度检选</h3>
      <p style="font-size:0.82rem;color:#c4a574">未合格检厚不得进入裁样发运扣面积。</p>
      <table class="data">
        <thead><tr><th>单号</th><th>鞣场次</th><th>样片</th><th>毫米</th><th>判定</th><th>合格</th></tr></thead>
        <tbody>
          <tr v-for="s in sessions" :key="s.id">
            <td>{{ s.session_code }}</td><td>{{ s.batch_code }}</td><td>{{ s.sample_no }}</td>
            <td>{{ s.thick_mm }}</td><td>{{ s.verdict }}</td>
            <td><span class="tag" :class="s.pass_flag?'ok':'bad'">{{ s.pass_flag?'合格':'不合格' }}</span></td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="panel" v-if="canWrite">
      <h3>登记测厚</h3>
      <div class="row">
        <label>检单号<input v-model="form.session_code"/></label>
        <label>鞣场次<select v-model="form.batch_id"><option :value="null">已结批</option>
          <option v-for="b in batches" :key="b.id" :value="b.id">{{ b.batch_code }}</option></select></label>
        <label>样片号<input v-model="form.sample_no"/></label>
        <label>厚度mm<input type="number" step="0.01" v-model.number="form.thick_mm"/></label>
        <button class="btn" @click="record">保存</button>
      </div>
    </div>
  </div>
  `,
};