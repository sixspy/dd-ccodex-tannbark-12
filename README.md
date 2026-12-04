# 制革鞣制台（tannbark）

**所属领域**：其它垂类 · 制革·鞣液封存与成革检选发运

主骨：生皮入池 → 浸酸测值 → 鞣液配方封存 → 鞣制场次结批 → 厚度检选 → 成革库位 → 裁样发运扣皮面积。

## 一键起栈

```bash
cd projects/28-tannbark
docker compose up -d --build
```

浏览器访问：`http://localhost:13240`

- 工段长：`tanner` / `bark-demo`
- 只读：`viewer` / `bark-demo`

## 本地开发

```bash
cd projects/28-tannbark
pip install -r requirements.txt
set TANNBARK_DB=data/tannbark.db
uvicorn app:app --port 13240 --reload
pytest -q
```

## 不变量

1. 未封存鞣液配方禁止开**正式**鞣制结批。
2. 未合格厚度检禁止裁样发运扣皮面积。
3. 外置 pH 计 / 浴温探头为具名空桩（`backend/ph_stub.py`、`backend/bath_temp_stub.py`）。
4. 鼓次外键必须等于入池单本池主键：邻池串号整笔拒写（tannbark-12，鼓次挂池闸 + 同事务开账）。