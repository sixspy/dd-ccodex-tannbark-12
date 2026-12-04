const ViewHides = {
  props: { canWrite: Boolean },
  emits: ["msg"],
  data() {
    return {
      lots: [],
      vats: [],
      pools: [],
      reconcile: [],
      form: { entry_code: "", lot_id: null, vat_id: null, soak_hours: 12 },
    };
  },
  async mounted() {
    await this.reload();
  },
  methods: {
    async reload() {
      try {
        const [l, v, p, rc] = await Promise.all([
          BarkApi.lots(),
          BarkApi.vats(),
          BarkApi.pools(),
          BarkApi.poolsReconcile(),
        ]);
        this.lots = l.items || [];
        this.vats = v.items || [];
        this.pools = p.items || [];
        this.reconcile = rc.items || [];
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    reconcileFor(poolId) {
      return this.reconcile.find((x) => x.pool_id === poolId) || null;
    },
    async lockLot(id) {
      try {
        await BarkApi.lockLot(id);
        this.$emit("msg", "批次已锁定");
        await this.reload();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async openPool() {
      try {
        await BarkApi.poolOpen({
          ...this.form,
          lot_id: Number(this.form.lot_id),
          vat_id: Number(this.form.vat_id),
          soak_hours: Number(this.form.soak_hours),
        });
        this.$emit("msg", "入池成功");
        await this.reload();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h3>生皮批次</h3>
      <table class="data">
        <thead><tr><th>批号</th><th>畜种</th><th>头数</th><th>毛面积</th><th>余额</th><th>状态</th><th>锁</th><th></th></tr></thead>
        <tbody>
          <tr v-for="l in lots" :key="l.id">
            <td>{{ l.lot_code }}</td><td>{{ l.species_name }}</td><td>{{ l.head_count }}</td>
            <td>{{ l.gross_area_m2 }}</td><td>{{ l.remain_area_m2 }}</td><td>{{ l.status }}</td>
            <td><span class="tag" :class="l.locked?'ok':''">{{ l.locked?'已锁':'未锁' }}</span></td>
            <td><button class="btn" v-if="canWrite && !l.locked" @click="lockLot(l.id)">锁定</button></td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="panel">
      <h3>鞣槽状态</h3>
      <table class="data">
        <thead><tr><th>槽号</th><th>容量头</th><th>状态</th><th>设定浴温</th></tr></thead>
        <tbody>
          <tr v-for="v in vats" :key="v.id">
            <td>{{ v.vat_code }}</td><td>{{ v.capacity_heads }}</td><td>{{ v.status }}</td><td>{{ v.bath_temp_c }}℃</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="panel" v-if="canWrite">
      <h3>登记入池</h3>
      <div class="row">
        <label>入池单号<input v-model="form.entry_code"/></label>
        <label>批次<select v-model="form.lot_id"><option :value="null">选择</option>
          <option v-for="l in lots" :key="l.id" :value="l.id">{{ l.lot_code }}</option></select></label>
        <label>鞣槽<select v-model="form.vat_id"><option :value="null">选择</option>
          <option v-for="v in vats" :key="v.id" :value="v.id">{{ v.vat_code }}</option></select></label>
        <label>浸泡时<input type="number" v-model.number="form.soak_hours"/></label>
        <button class="btn" @click="openPool">确认入池</button>
      </div>
    </div>
    <div class="panel">
      <h3>入池台账</h3>
      <table class="data">
        <thead><tr><th>单号</th><th>批号</th><th>槽</th><th>状态</th><th>鼓次挂池核对</th><th>操作员</th></tr></thead>
        <tbody>
          <tr v-for="p in pools" :key="p.id">
            <td>{{ p.entry_code }}</td><td>{{ p.lot_code }}</td><td>{{ p.vat_code }}</td>
            <td>{{ p.status }}</td>
            <td>
              <span v-if="reconcileFor(p.id) && reconcileFor(p.id).mismatch_count > 0"
                    class="tag bad">
                错挂 {{ reconcileFor(p.id).mismatch_count }} 笔
              </span>
              <span v-else class="tag ok">本池一致</span>
            </td>
            <td>{{ p.operator }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="panel" v-if="reconcile.some(r => r.mismatch_count > 0)">
      <h3>鼓次挂池对账（错挂标红）</h3>
      <p style="font-size:0.82rem;color:#c4a574">
        鼓次外键必须等于本池主键；下表为鼓次号挂错池号致错浴开账的存量错账，不得刷成合法。
      </p>
      <table class="data">
        <thead><tr><th>入池单</th><th>本池</th><th>鼓次</th><th>误挂鞣槽</th><th>问题</th></tr></thead>
        <tbody>
          <template v-for="r in reconcile" :key="r.pool_id">
            <tr v-for="b in r.batches.filter(x => !x.consistent)" :key="b.batch_id">
              <td>{{ r.entry_code }}</td>
              <td>{{ r.vat_code }}</td>
              <td>{{ b.batch_code }}</td>
              <td><span class="tag bad">{{ b.batch_vat_code }}</span></td>
              <td>{{ b.issue }}</td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
  </div>
  `,
};