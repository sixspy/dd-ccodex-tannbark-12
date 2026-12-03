const ViewHides = {
  props: { canWrite: Boolean },
  emits: ["msg"],
  data() {
    return {
      lots: [],
      vats: [],
      pools: [],
      form: { entry_code: "", lot_id: null, vat_id: null, soak_hours: 12 },
    };
  },
  async mounted() {
    await this.reload();
  },
  methods: {
    async reload() {
      try {
        const [l, v, p] = await Promise.all([BarkApi.lots(), BarkApi.vats(), BarkApi.pools()]);
        this.lots = l.items || [];
        this.vats = v.items || [];
        this.pools = p.items || [];
      } catch (e) {
        this.$emit("msg", e.message);
      }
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
        <thead><tr><th>单号</th><th>批号</th><th>槽</th><th>状态</th><th>操作员</th></tr></thead>
        <tbody>
          <tr v-for="p in pools" :key="p.id">
            <td>{{ p.entry_code }}</td><td>{{ p.lot_code }}</td><td>{{ p.vat_code }}</td>
            <td>{{ p.status }}</td><td>{{ p.operator }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
  `,
};