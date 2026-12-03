const ViewBins = {
  props: { canWrite: Boolean },
  emits: ["msg"],
  data() {
    return {
      bins: [],
      batches: [],
      form: { bin_id: null, batch_id: null, area_m2: 10 },
    };
  },
  async mounted() {
    await this.reload();
  },
  methods: {
    async reload() {
      try {
        const [b, t] = await Promise.all([BarkApi.bins(), BarkApi.batches()]);
        this.bins = b.items || [];
        this.batches = (t.items || []).filter((x) => x.formal_close === 1);
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async assign() {
      try {
        await BarkApi.binAssign(Number(this.form.bin_id), {
          batch_id: Number(this.form.batch_id),
          area_m2: Number(this.form.area_m2),
        });
        this.$emit("msg", "入库成功");
        await this.reload();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h3>成革库位</h3>
      <table class="data">
        <thead><tr><th>库位</th><th>巷道</th><th>层</th><th>容量</th><th>已用</th><th>批次</th><th>状态</th></tr></thead>
        <tbody>
          <tr v-for="b in bins" :key="b.id">
            <td>{{ b.bin_code }}</td><td>{{ b.aisle }}</td><td>{{ b.tier }}</td>
            <td>{{ b.capacity_m2 }}</td><td>{{ b.used_m2 }}</td><td>{{ b.batch_code || '—' }}</td>
            <td>{{ b.status }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="panel" v-if="canWrite">
      <h3>成革上架</h3>
      <div class="row">
        <label>库位<select v-model="form.bin_id"><option :value="null">选择</option>
          <option v-for="b in bins" :key="b.id" :value="b.id">{{ b.bin_code }}</option></select></label>
        <label>正式批次<select v-model="form.batch_id"><option :value="null">选择</option>
          <option v-for="t in batches" :key="t.id" :value="t.id">{{ t.batch_code }}</option></select></label>
        <label>面积㎡<input type="number" step="0.1" v-model.number="form.area_m2"/></label>
        <button class="btn" @click="assign">上架</button>
      </div>
    </div>
  </div>
  `,
};