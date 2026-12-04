const ViewBatches = {
  props: { canWrite: Boolean },
  emits: ["msg"],
  data() {
    return {
      batches: [],
      vats: [],
      recipes: [],
      pools: [],
      badBatchIds: new Set(),
      form: {
        batch_code: "",
        vat_id: null,
        recipe_id: null,
        pool_id: null,
        head_in: 30,
        note: "",
      },
    };
  },
  async mounted() {
    await this.reload();
  },
  methods: {
    async reload() {
      try {
        const [b, v, r, p, rc] = await Promise.all([
          BarkApi.batches(),
          BarkApi.vats(),
          BarkApi.recipes(),
          BarkApi.pools(),
          BarkApi.poolsReconcile(),
        ]);
        this.batches = b.items || [];
        this.vats = v.items || [];
        this.recipes = r.items || [];
        this.pools = p.items || [];
        const bad = new Set();
        (rc.items || []).forEach((pool) =>
          pool.batches.forEach((row) => {
            if (!row.consistent) bad.add(row.batch_id);
          })
        );
        this.badBatchIds = bad;
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async openBatch() {
      try {
        await BarkApi.batchOpen({
          ...this.form,
          vat_id: Number(this.form.vat_id),
          recipe_id: Number(this.form.recipe_id),
          pool_id: this.form.pool_id ? Number(this.form.pool_id) : null,
          head_in: Number(this.form.head_in),
        });
        this.$emit("msg", "鞣制场次已开");
        await this.reload();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async closeBatch(id, mode) {
      try {
        await BarkApi.batchClose(id, mode);
        this.$emit("msg", mode === "formal" ? "正式结批完成" : "临时结批完成");
        await this.reload();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h3>鞣制场次</h3>
      <table class="data">
        <thead><tr><th>场次</th><th>槽</th><th>配方</th><th>封存</th><th>头数</th><th>状态</th><th>正式</th><th>挂池核对</th><th></th></tr></thead>
        <tbody>
          <tr v-for="b in batches" :key="b.id">
            <td>{{ b.batch_code }}</td><td>{{ b.vat_code }}</td><td>{{ b.recipe_code }}</td>
            <td><span class="tag" :class="b.sealed?'ok':''">{{ b.sealed?'配方已封':'草案' }}</span></td>
            <td>{{ b.head_in }}</td><td>{{ b.status }}</td>
            <td><span class="tag" :class="b.formal_close?'ok':''">{{ b.formal_close?'是':'否' }}</span></td>
            <td>
              <span v-if="badBatchIds.has(b.id)" class="tag bad">挂错邻池</span>
              <span v-else-if="b.pool_id" class="tag ok">本池一致</span>
              <span v-else class="tag wait">未挂池</span>
            </td>
            <td>
              <button class="btn" v-if="canWrite && b.status==='鞣制中'" @click="closeBatch(b.id,'formal')">正式结批</button>
              <button class="btn btn-ghost" v-if="canWrite && b.status==='鞣制中' && !b.sealed" @click="closeBatch(b.id,'informal')">临时结批</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="panel" v-if="canWrite">
      <h3>开鞣场次</h3>
      <div class="row">
        <label>场次号<input v-model="form.batch_code"/></label>
        <label>鞣槽<select v-model="form.vat_id"><option :value="null">选择</option>
          <option v-for="v in vats" :key="v.id" :value="v.id">{{ v.vat_code }}</option></select></label>
        <label>配方<select v-model="form.recipe_id"><option :value="null">选择</option>
          <option v-for="r in recipes" :key="r.id" :value="r.id">{{ r.recipe_code }}</option></select></label>
        <label>入池<select v-model="form.pool_id"><option :value="null">可选</option>
          <option v-for="p in pools" :key="p.id" :value="p.id">{{ p.entry_code }}</option></select></label>
        <label>头数<input type="number" v-model.number="form.head_in"/></label>
        <button class="btn" @click="openBatch">开场</button>
      </div>
    </div>
  </div>
  `,
};