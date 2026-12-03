const ViewSeal = {
  props: { canWrite: Boolean },
  emits: ["msg"],
  data() {
    return {
      recipes: [],
      seals: [],
      form: {
        recipe_code: "",
        tannin_pct: 20,
        salt_pct: 8,
        fatliquor_pct: 3,
        target_ph: 4.0,
        note: "",
      },
      sealForm: { recipe_id: null, event_code: "", memo: "" },
    };
  },
  async mounted() {
    await this.reload();
  },
  methods: {
    async reload() {
      try {
        const [r, s] = await Promise.all([BarkApi.recipes(), BarkApi.seals()]);
        this.recipes = r.items || [];
        this.seals = s.items || [];
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async createRecipe() {
      try {
        await BarkApi.recipeCreate(this.form);
        this.$emit("msg", "配方已建");
        await this.reload();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async doSeal() {
      try {
        await BarkApi.recipeSeal(Number(this.sealForm.recipe_id), {
          event_code: this.sealForm.event_code,
          memo: this.sealForm.memo,
        });
        this.$emit("msg", "鞣液已封存");
        await this.reload();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h3>鞣液配方台账</h3>
      <p style="font-size:0.82rem;color:#c4a574;margin-bottom:10px">未封存配方不得用于正式鞣制结批。</p>
      <table class="data">
        <thead><tr><th>编号</th><th>鞣剂%</th><th>盐%</th><th>加脂%</th><th>目标pH</th><th>版次</th><th>封存</th></tr></thead>
        <tbody>
          <tr v-for="r in recipes" :key="r.id">
            <td>{{ r.recipe_code }}</td><td>{{ r.tannin_pct }}</td><td>{{ r.salt_pct }}</td>
            <td>{{ r.fatliquor_pct }}</td><td>{{ r.target_ph }}</td><td>{{ r.version }}</td>
            <td><span class="tag" :class="r.sealed?'ok':'bad'">{{ r.sealed?'已封存':'草案' }}</span></td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="panel" v-if="canWrite">
      <h3>新建配方</h3>
      <div class="row">
        <label>编号<input v-model="form.recipe_code"/></label>
        <label>鞣剂%<input type="number" v-model.number="form.tannin_pct"/></label>
        <label>盐%<input type="number" v-model.number="form.salt_pct"/></label>
        <label>加脂%<input type="number" v-model.number="form.fatliquor_pct"/></label>
        <label>目标pH<input type="number" step="0.1" v-model.number="form.target_ph"/></label>
        <button class="btn" @click="createRecipe">保存草案</button>
      </div>
    </div>
    <div class="panel" v-if="canWrite">
      <h3>封存配方</h3>
      <div class="row">
        <label>配方<select v-model="sealForm.recipe_id"><option :value="null">未封存草案</option>
          <option v-for="r in recipes.filter(x=>!x.sealed)" :key="r.id" :value="r.id">{{ r.recipe_code }}</option></select></label>
        <label>封存单号<input v-model="sealForm.event_code"/></label>
        <label>备注<input v-model="sealForm.memo"/></label>
        <button class="btn" @click="doSeal">执行封存</button>
      </div>
    </div>
    <div class="panel">
      <h3>封存留痕</h3>
      <table class="data">
        <thead><tr><th>单号</th><th>配方</th><th>校验摘要</th><th>封存人</th><th>时间</th></tr></thead>
        <tbody>
          <tr v-for="e in seals" :key="e.id">
            <td>{{ e.event_code }}</td><td>{{ e.recipe_code }}</td><td>{{ e.checksum }}</td>
            <td>{{ e.sealed_by }}</td><td>{{ e.sealed_at }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
  `,
};