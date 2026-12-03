const ViewShip = {
  props: { canWrite: Boolean },
  emits: ["msg"],
  data() {
    return {
      orders: [],
      bins: [],
      gauges: [],
      ledger: [],
      lotId: 3,
      form: { order_code: "", bin_id: null, gauge_id: null, sample_m2: 1.5, ship_to: "" },
    };
  },
  async mounted() {
    await this.reload();
  },
  methods: {
    async reload() {
      try {
        const [o, b, g] = await Promise.all([
          BarkApi.cutOrders(),
          BarkApi.bins(),
          BarkApi.gaugeList(),
        ]);
        this.orders = o.items || [];
        this.bins = (b.items || []).filter((x) => x.used_m2 > 0);
        this.gauges = (g.items || []).filter((x) => x.pass_flag === 1);
        await this.loadLedger();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async loadLedger() {
      try {
        const r = await BarkApi.ledger(this.lotId);
        this.ledger = r.items || [];
      } catch (e) {
        this.ledger = [];
      }
    },
    async createOrder() {
      try {
        await BarkApi.cutCreate({
          ...this.form,
          bin_id: Number(this.form.bin_id),
          gauge_id: Number(this.form.gauge_id),
          sample_m2: Number(this.form.sample_m2),
        });
        this.$emit("msg", "发运单已建");
        await this.reload();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async ship(id) {
      try {
        await BarkApi.cutShip(id);
        this.$emit("msg", "已发运并扣面积");
        await this.reload();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h3>裁样发运</h3>
      <table class="data">
        <thead><tr><th>单号</th><th>库位</th><th>检单</th><th>样㎡</th><th>去向</th><th>状态</th><th>合格检</th><th></th></tr></thead>
        <tbody>
          <tr v-for="o in orders" :key="o.id">
            <td>{{ o.order_code }}</td><td>{{ o.bin_code }}</td><td>{{ o.session_code || '—' }}</td>
            <td>{{ o.sample_m2 }}</td><td>{{ o.ship_to }}</td><td>{{ o.status }}</td>
            <td><span class="tag" :class="o.pass_flag?'ok':'bad'">{{ o.pass_flag?'是':'否' }}</span></td>
            <td><button class="btn" v-if="canWrite && o.status!=='已发运'" @click="ship(o.id)">确认发运</button></td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="panel" v-if="canWrite">
      <h3>新建裁样单</h3>
      <div class="row">
        <label>单号<input v-model="form.order_code"/></label>
        <label>库位<select v-model="form.bin_id"><option :value="null">在库</option>
          <option v-for="b in bins" :key="b.id" :value="b.id">{{ b.bin_code }}</option></select></label>
        <label>合格检厚<select v-model="form.gauge_id"><option :value="null">选择</option>
          <option v-for="g in gauges" :key="g.id" :value="g.id">{{ g.session_code }}</option></select></label>
        <label>样㎡<input type="number" step="0.1" v-model.number="form.sample_m2"/></label>
        <label>客户<input v-model="form.ship_to"/></label>
        <button class="btn" @click="createOrder">建单</button>
      </div>
    </div>
    <div class="panel">
      <h3>皮面积台账（示例批次 {{ lotId }}）</h3>
      <table class="data">
        <thead><tr><th>参照</th><th>变动㎡</th><th>余额</th><th>时间</th><th>备注</th></tr></thead>
        <tbody>
          <tr v-for="e in ledger" :key="e.id">
            <td>{{ e.ref_kind }}#{{ e.ref_id }}</td><td>{{ e.delta_m2 }}</td><td>{{ e.balance_m2 }}</td>
            <td>{{ e.logged_at }}</td><td>{{ e.memo }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
  `,
};