'use strict';
(() => {
  const $ = s => document.querySelector(s),
    root = $('#content'),
    form = $('form')
  const menu = {
    overview: '工作台',
    species: '鱼鉴管理',
    assets: '鱼种资产中心',
    events: '发布记录',
    users: '用户管理',
    catches: '鱼获管理',
    gaps: '图片核查'
  }
  const aliases = {
    "bighead_carp": "胖头鱼 花鲢 yong yu pang tou yu hua lian",
    "black_carp": "螺蛳青 qing yu luo si qing",
    "blunt_snout_bream": "武昌鱼 团头鲂 bian yu wu chang yu tuan tou fang",
    "chinese_catfish": "鲇鱼 nian yu nian yu",
    "common_carp": "li yu",
    "crucian_carp": "鲫瓜子 ji yu ji gua zi",
    "grass_carp": "草鲩 cao yu cao huan",
    "largemouth_bass": "鲈鱼 大口黑鲈 jia zhou lu lu yu da kou hei lu",
    "mandarin_fish": "桂鱼 gui yu gui yu",
    "sharpbelly": "白条鱼 bai tiao bai tiao yu",
    "silver_carp": "鲢鱼 bai lian lian yu",
    "snakehead": "乌鳢 hei yu wu li",
    "tilapia": "非洲鲫鱼 luo fei yu fei zhou ji yu",
    "topmouth_culter": "翘嘴 qiao zui bo qiao zui",
    "yellow_catfish": "黄颡鱼 嘎鱼 huang gu yu huang sang yu ga yu",
    "mud_carp": "土鲮 鲮公 ling yu tu ling ling gong",
    "chinese_hooksnout_carp": "马口 ma kou yu ma kou",
    "yellowcheek": "黄颊鱼 水老虎 gan yu huang jia yu shui lao hu",
    "yellowfin_culter": "黄尾 黄片 huang wei gu huang wei huang pian",
    "redfin_culter": "赤眼鳟 红眼鱼 hong yan zun chi yan zun hong yan yu"
  }
  const names = {
    latest_at: '最近鱼获',
    species_count: '去重鱼种',
    longest: '最长记录 cm',
    users: '用户',
    catches: '有效鱼获',
    species: '在册鱼种',
    ready: '数据库就绪',
    active_slots: '生效槽位（含旧卡）',
    historical: '历史缺图清单',
    sampled_at: '采样时间',
    origin: '记录来源',
    nickname: '昵称',
    disabled: '已禁用',
    created_at: '创建时间',
    avatar: '头像',
    consent: '模型改进授权',
    user_id: '所属用户',
    species_id: '鱼种编号',
    species_name: '鱼种',
    length_cm: '长度 cm',
    weight_kg: '重量 kg',
    captured_at: '捕获时间',
    bside_status: 'B 面状态',
    photo: '主图',
    bside: 'B 面',
    name_cn: '中文名',
    reference: '对象指纹',
    active: '当前生效',
    refs: '引用数',
    state: '对象状态',
    version: '版本',
    asset_role: '槽位',
    status: '发布状态',
    visual_qa_result: '视觉审核',
    content_qa_result: '内容审核',
    id: '编号'
  }
  const labels = {
    COVER_HERO: '封面',
    HERO: '鱼种概览',
    IDENTIFICATION: '辨识',
    ECO: '生态',
    GEAR: '装备',
    SKILL: '作钓'
  }

  function el(parent, tag, text, attrs = {}) {
    const n = document.createElement(tag);
    n.textContent = text ?? '';
    Object.assign(n, attrs);
    parent.append(n);
    return n
  }
  const link = (p, t, url) => el(p, 'a', t, {
    href: '#' + url
  })
  const date = d => d == null ? '待核验' : new Date(d).toLocaleString('zh-CN', {
    timeZone: 'Asia/Shanghai'
  })
  const show = (k, v) => v == null ? '待核' : typeof v === 'boolean' ? (v ? '是' : '否') : k.endsWith('_at') ?
    date(v) : String(v)
  let me, seq = 0
  async function get(url) {
    const r = await fetch('api/v1/' + url, {
      cache: 'no-store'
    })
    if (r.status === 401) {
      document.body.replaceChildren();
      location.replace('/');
      throw Error('登录过期')
    }
    if (!r.ok) throw Error(r.status === 403 ? '无访问权限，请核对 Google 身份' : '暂时无法加载，请检查服务或筛选条件')
    return r.json()
  }

  function image(p, kind, id) {
    if (!me.media) return
    const btn = el(p, 'button', '查看图片')
    btn.onclick = () => {
      btn.remove();
      const img = el(p, 'img', '', {
        alt: '预览'
      });
      img.onerror = () => img.replaceWith('缺图或无权限');
      img.src = 'api/v1/media/' + kind + '/' + encodeURIComponent(id)
    }
  }

  function cards(row, slot = false) {
    const grid = el(root, 'div', '', {
      className: 'grid'
    })
    for (const [k, v] of Object.entries(row)) {
      const a = el(grid, 'article', labels[k] || names[k] || k)
      el(a, 'div', slot ? (v ? (String(v).startsWith("c") ? "旧卡 #" + v.slice(1) : "#" + v) : '缺少有效绑定') :
        show(k, v))
      if (slot && v) image(a, 'asset', v)
    }
  }

  function table(rows, type) {
    if (!rows.length) {
      el(root, 'p', '暂无记录');
      return
    }
    const t = el(el(root, 'div', '', {
        className: 'scroll',
        tabIndex: 0
      }), 'table'),
      head = el(t, 'tr')
    const cols = Object.keys(rows[0]);
    if (type !== 'gaps') el(head, 'th', '操作')
    cols.forEach(k => el(head, 'th', names[k] || k))
    for (const row of rows) {
      const tr = el(t, 'tr')
      if (type === 'versions') image(el(tr, 'td'), 'asset', row.id)
      else if (type !== 'gaps') link(el(tr, 'td'), '详情', type + '/' + encodeURIComponent(row.id))
      for (const k of cols) {
        const td = el(tr, 'td')
        if (k === 'user_id') link(td, row[k], 'users/' + encodeURIComponent(row[k]))
        else if (k === 'species_name') link(td, row[k], 'species/' + encodeURIComponent(row.species_id))
        else if (['avatar', 'photo'].includes(k)) {
          if (row[k] && me.media) el(td, 'img', '', {
            className: 'mini',
            loading: 'lazy',
            alt: '图片不可读',
            src: 'api/v1/media/' + (k === 'photo' ? 'catch' : 'avatar') + '/' + encodeURIComponent(row
              .id) + '?size=192'
          })
          else td.textContent = row[k] ? '无权限' : '缺图'
        } else td.textContent = show(k, row[k])
      }
    }
  }

  function filters(type, q) {
    const fields = {
      users: {
        q: '昵称 / 用户 ID',
        status: '账号状态',
        sort: '注册时间'
      },
      catches: {
        q: '鱼种 / 编号',
        sort: '捕获时间',
        user_id: '用户编号',
        species_id: '鱼种编号',
        from: '起始日期',
        to: '结束日期'
      }
    } [type]
    if (!fields) return
    form.className = 'row bar filters'
    for (const [name, label] of Object.entries(fields)) {
      const n = el(form, ['sort', 'status'].includes(name) ? 'select' : 'input', '', {
        name,
        placeholder: label,
        title: label
      })
      n.setAttribute('aria-label', label)
      if (name === 'sort')
        for (const [value, t] of [
            ['desc', '最新优先'],
            ['asc', '最早优先']
          ]) el(n, 'option', t, {
          value
        })
      if (name === 'status')
        for (const [value, t] of [
            ['', '全部状态'],
            ['enabled', '正常'],
            ['disabled', '已禁用']
          ]) el(n, 'option', t, {
          value
        })
      if (['from', 'to'].includes(name)) n.type = 'date'
      n.value = q.get(name) || (name === 'sort' ? 'desc' : '')
    }
    el(form, 'button', '查询')
    form.onsubmit = e => {
      e.preventDefault();
      const p = new URLSearchParams();
      for (const [k, v] of new FormData(form))
        if (v) p.set(k, v);
      location.hash = type + '?' + p
    }
  }
  const roles = Object.keys(labels),
    titles = ['列表封面', '鱼种概览', '辨识特征', '生态习性', '装备建议', '作钓要点']
  const writable = () => !!document.documentElement.dataset.writes
  const iconPaths = [
    'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
    'M2 12Q10 1 18 10L22 7V17L18 14Q10 23 2 12Z M8 11h.5 M14 8Q10 12 14 16',
    'M2 7L12 2L22 7L12 12Z M2 12L12 17L22 12 M2 17L12 22L22 17',
    'M4 5V1M4 5H9 M4 5A10 10 0 1 1 2 13 M12 6V12L16 14',
    'M14 21V18Q14 14 8 14T2 18V21M8 3a4 4 0 1 0 .01 0 M16 3Q23 7 16 11 M17 14Q22 15 22 20',
    'M2 7 Q5 4 9 7T16 7T22 7 M2 12 Q5 9 9 12T16 12T22 12 M2 17 Q5 14 9 17T16 17T22 17',
    'M10 3A7 7 0 1 0 10.01 3M15 15L21 21',
    'M3 3h18v18H3Z M3 17L8 12L12 16L16 10L21 16 M9 8a1 1 0 1 0 0 .1',
    'M12 3L22 20H2Z M12 9v4m0 3v.2', 'M4 20l1-5L17 3l4 4L9 19Z M14 6l4 4', 'M12 3v18M3 12h18',
    'M5 5l14 14M5 19L19 5', 'M4 15v5h16v-5M12 16V3L7 8M12 3l5 5',
    'M3 8V3h5 M16 3h5v5M3 16v5h5M16 21h5v-5', 'M4 12l5 5L20 6', 'M5 8h14M5 12h14M5 16h14',
    'M4 18V9M11 18V4M18 18v-6'
  ]

  function icon(i) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
    const path = document.createElementNS(svg.namespaceURI, 'path')
    path.setAttribute('d', iconPaths[i]);
    svg.setAttribute('viewBox', '0 0 24 24')
    svg.append(path);
    return svg
  }

  function stats(entries) {
    const box = el(root, 'div', '', {
      className: 'stats'
    })
    for (const [name, value, go] of entries) {
      const a = el(box, 'article', '', {
        className: 'stat'
      })
      el(a, 'i').append(icon([7, 8, 9, 3][box.children.length - 1]))
      const label = el(a, 'div')
      el(label, 'small', name);
      el(label, 'strong', value)
      if (go) {
        a.tabIndex = 0;
        a.onclick = go;
        a.onkeydown = e => {
          if (e.key === 'Enter') go()
        }
      }
    }
  }

  function zoom(src) {
    const d = el(document.body, 'dialog', '', {
      className: 'view'
    })
    const bar = el(d, 'div', '', {
      className: 'row'
    })
    el(bar, 'b', '大图预览');
    el(bar, 'span', '', {
      className: 'right'
    })
    const minus = el(bar, 'button', '－'),
      out = el(bar, 'b', '100%'),
      plus = el(bar, 'button', '＋')
    el(bar, 'button', '关闭').onclick = () => d.close()
    const box = el(d, 'div', '', {
      className: 'zoom'
    })
    const img = el(box, 'img', '', {
      src,
      alt: '放大预览'
    })
    let scale = 1

    function adjust(delta) {
      if (!img.naturalWidth) return
      scale = Math.min(4, Math.max(.5, scale + delta))
      const fit = Math.min(box.clientWidth / img.naturalWidth, box.clientHeight / img.naturalHeight)
      img.width = Math.round(img.naturalWidth * fit * scale)
      img.height = Math.round(img.naturalHeight * fit * scale)
      box.scrollLeft = (box.scrollWidth - box.clientWidth) / 2
      box.scrollTop = (box.scrollHeight - box.clientHeight) / 2
      out.textContent = scale * 100 + '%'
    }
    img.onload = () => adjust(0)
    minus.onclick = () => adjust(-.5);
    plus.onclick = () => adjust(.5)
    const observer = new ResizeObserver(() => adjust(0))
    observer.observe(box)
    d.onclose = () => {
      observer.disconnect();
      d.remove()
    };
    d.showModal()
  }

  function openSlot(row, rows) {
    if (writable() && row.state !== '绑定冲突') return editor(row, rows)
    const d = el(document.body, 'dialog', '', {
      className: 'editor'
    })
    el(d, 'button', '关闭').onclick = () => d.close()
    el(d, 'h2', row.name_cn + ' · ' + titles[roles.indexOf(row.role)])
    el(d, 'p', row.state + ' · 仅查看，编辑未开放')
    if (row.ref && me.media) el(el(d, 'div', '', {
      className: 'stage'
    }), 'img', '', {
      src: 'api/v1/media/asset/' + row.ref + '?size=1600'
    }).onclick = e => zoom(e.target.src)
    d.onclose = () => d.remove();
    d.showModal()
  }
  let disposeImages = () => {}
  const thumbCache = new Map()

  function remember(key, canvas) {
    if (thumbCache.size >= 120) thumbCache.delete(thumbCache.keys().next().value)
    thumbCache.set(key, canvas)
  }

  function thumbnails(box) {
    disposeImages()
    const queue = new Set(),
      jobs = new Map(),
      cache = thumbCache
    let stopped = false

    function pump() {
      while (!stopped && queue.size && jobs.size < 4) {
        const img = queue.values().next().value
        queue.delete(img)
        const key = img.dataset.cache
        if (cache.has(key)) {
          const saved = cache.get(key)
          img.width = saved.width;
          img.height = saved.height
          img.getContext('2d').drawImage(saved, 0, 0)
          observer.unobserve(img);
          continue
        }
        const abort = new AbortController()
        jobs.set(img, abort)
        fetch(img.dataset.src, {
          signal: abort.signal,
          cache: 'no-store'
        }).then(async r => {
          if (r.status === 401) {
            document.body.replaceChildren();
            location.replace('/');
            throw Error('登录过期')
          }
          if (!r.ok) throw Error(r.status === 403 ? '无权限' : '图片不可读')
          const bitmap = await createImageBitmap(await r.blob())
          if (!abort.signal.aborted) {
            img.width = bitmap.width;
            img.height = bitmap.height
            img.getContext('2d').drawImage(bitmap, 0, 0)
            remember(key, img.cloneNode(false))
            thumbCache.get(key).getContext('2d').drawImage(img, 0, 0)
            observer.unobserve(img)
          }
          bitmap.close()
        }).catch(e => {
          if (!abort.signal.aborted) img.replaceWith(e.message)
        }).finally(() => {
          jobs.delete(img);
          pump()
        })
      }
    }
    const observer = new IntersectionObserver(entries => {
      for (const {
          target,
          isIntersecting
        }
        of entries) {
        if (isIntersecting) queue.add(target)
        else {
          queue.delete(target);
          jobs.get(target)?.abort()
        }
      }
      pump()
    }, {
      root: box
    })
    box.querySelectorAll('canvas[data-src]').forEach(img => observer.observe(img))
    disposeImages = () => {
      stopped = true;
      observer.disconnect();
      jobs.forEach(a => a.abort())
    }
  }
  async function inspectFile(f) {
    const mime = {
      'jpg': 'image/jpeg',
      'jpeg': 'image/jpeg',
      'webp': 'image/webp',
      'png': 'image/png'
    } [f.name.split('.').pop().toLowerCase()]
    if (!mime || mime !== f.type || !f.size || f.size > 10485760) throw Error('扩展名、类型或大小不符合要求')
    const bytes = await f.arrayBuffer(),
      header = new Uint8Array(bytes)
    const tag = (at, len) => String.fromCharCode(...header.slice(at, at + len))
    const detected = tag(0, 4) === 'RIFF' && tag(8, 4) === 'WEBP' ? 'image/webp' :
      header[0] === 137 && tag(1, 3) === 'PNG' ? 'image/png' :
      header[0] === 255 && header[1] === 216 && header[2] === 255 ? 'image/jpeg' : ''
    if (detected !== mime) throw Error('文件内容与类型不符')
    if (window.ImageDecoder) {
      const decoder = new ImageDecoder({
        data: bytes,
        type: mime
      })
      try {
        await decoder.tracks.ready
        if (decoder.tracks.selectedTrack.animated) throw Error('不支持动画')
      } finally {
        decoder.close()
      }
    }
    const bitmap = await createImageBitmap(f)
    const {
      width,
      height
    } = bitmap
    bitmap.close()
    if (width * height > 24000000) throw Error('超过 2400 万像素')
    return width + ' × ' + height
  }

  function batchEditor(rows) {
    const d = el(document.body, 'dialog', '', {
      className: 'editor batch'
    })
    let busy = false,
      stop = false,
      jobs = []
    const head = el(d, 'div', '', {
      className: 'head row'
    })
    el(head, 'h2', '批量选图')
    el(head, 'button', '关闭', {
      className: 'right link'
    }).onclick = () => {
      if (!busy) d.close()
    }
    d.onclose = () => d.remove()
    d.oncancel = e => {
      if (busy) {
        stop = true;
        e.preventDefault()
      }
    }
    el(d, 'p', '先在本机核对。支持鱼种目录、00–05 文件名或 species_id__ROLE.webp，最多 120 张。只保存草稿。')
    const files = el(d, 'input', '', {
      type: 'file',
      multiple: true,
      title: '平铺文件'
    })
    const folder = el(d, 'input', '', {
      type: 'file',
      multiple: true,
      webkitdirectory: true,
      title: '素材根目录'
    })
    el(d, 'button', '选择目录', {
      className: 'drop'
    }).onclick = () => folder.click()
    el(d, 'button', '多选图片', {
      className: 'drop'
    }).onclick = () => files.click()
    const actions = el(d, 'div', '', {className: 'batchActions'})
    const reason = el(actions, 'input', '', {
      placeholder: '批量操作原因',
      maxLength: 150
    })
    const save = el(actions, 'button', '保存选中草稿', {
        className: 'main'
      }),
      retry = el(actions, 'button', '仅重试失败项')
    el(actions, 'button', '取消余项').onclick = () => stop = true
    el(actions, 'small', '不会自动发布。请逐张核对图片和文案。')
    const msg = el(d, 'p'),
      out = el(d, 'div')

    function lock(value) {
      busy = value;
      files.disabled = folder.disabled = save.disabled = retry.disabled = value
    }

    function parse(f) {
      const parts = (f.webkitRelativePath || f.name).replace(/\.[^.]+$/, '').split('/')
      const [id, name, ...rest] = parts.length === 1 ? parts[0].split('__') : parts.slice(-2)
      if (rest.length || parts.length > 3) return
      const index = ['00_cover_hero', '01_hero', '02_identification', '03_ecology', '04_gear', '05_skill']
        .indexOf(name)
      return rows.find(r => r.id === id && r.role === (index < 0 ? name : roles[index]))
    }
    files.onchange = folder.onchange = async e => {
      lock(true);
      stop = false;
      out.replaceChildren()
      const list = [...e.target.files];
      e.target.value = ''
      jobs = list.map(f => ({
        f,
        row: parse(f)
      }))
      for (const job of jobs) {
        const {
          row,
          f
        } = job, a = el(out, 'article', f.webkitRelativePath || f.name)
        const pick = job.pick = el(a, 'input', '', {
          type: 'checkbox',
          disabled: true
        })
        const status = job.status = el(a, 'span')
        try {
          if (stop) throw Error('已取消')
          if (list.length > 120) throw Error('超过 120 项，请分批选择')
          if (!row) throw Error('未知鱼种、槽位或命名冲突')
          if (jobs.filter(j => j.row === row).length !== 1) throw Error('重复目标')
          if (row.draft) throw Error('已有草稿')
          if (row.state === '绑定冲突') throw Error('绑定歧义')
          status.textContent = row.name_cn + ' · ' + row.role + ' · ' + await inspectFile(f)
          pick.disabled = false
        } catch (err) {
          status.textContent = '跳过 · ' + err.message
        }
      }
      lock(false)
    }
    async function run(again) {
      const why = reason.value.trim()
      if (!why || why.length > 150) {
        msg.textContent = '填写 1–150 字原因';
        return
      }
      lock(true);
      stop = false
      for (const job of jobs) {
        const {
          row,
          f,
          pick,
          status
        } = job
        if (pick.disabled || !pick.checked || again && !job.failed) continue
        if (stop) {
          status.textContent = '取消 · 未上传';
          continue
        }
        job.failed = false
        try {
          const data = await get('asset-history/' + row.id + '/' + row.role)
          if (data.locked) throw Error('上次回读异常，请先核对')
          if (data.entries.some(r => r.action === 'publish')) {
            status.textContent = '跳过 · 已有草稿';
            pick.disabled = true;
            continue
          }
          const key = crypto.randomUUID(),
            payload = new FormData()
          const body = {
            species_id: row.id,
            role: row.role,
            expected: data.expected,
            request_id: key,
            reason: why,
            target: '',
            mime: f.type
          }
          payload.append('meta', JSON.stringify(body))
          payload.append('image', f, 'upload.' + ({
            'image/jpeg': 'jpg',
            'image/png': 'png',
            'image/webp': 'webp'
          } [f.type]))
          status.textContent = '上传中'
          pick.disabled = true
          const result = await fetch('/admin/write/v1/upload', {
            method: 'POST',
            body: payload,
            headers: {
              'X-CSRF': data.csrf,
              'X-R323': '1',
              'Idempotency-Key': key
            }
          })
          if (!result.ok) {
            if (result.status < 500) pick.disabled = false
            throw Error('HTTP ' + result.status)
          }
          if ((await result.json()).state !== 'DRAFT') throw Error('需核对')
          status.textContent = '成功 · 草稿已保存';
          row.draft = true
        } catch (err) {
          job.failed = !pick.disabled;
          status.textContent = (job.failed ? '失败' : '结果未知，先核对记录') + ' · ' + err.message
        }
      }
      lock(false);
      render()
    }
    save.onclick = () => run(false);
    retry.onclick = () => run(true)
    d.showModal()
  }

  function matrix(data, q) {
    if (writable() && data.events) {
      const batch = el($('#tools'), 'button', '批量选图', {
        className: 'main'
      })
      batch.prepend(icon(12))
      batch.onclick = () => batchEditor(data.items)
    }
    const rows = data.items,
      groups = new Map()
    for (const row of rows) {
      if (!groups.has(row.id)) groups.set(row.id, new Map())
      groups.get(row.id).set(row.role, row)
    }
    const count = f => rows.filter(f).length
    const missing = r => ['当前缺失', '未绑定'].includes(r.state)
    const tests = {
      '全部': () => true,
      '待补图': missing,
      '有草稿': r => r.draft,
      '历史异常': r => r.historical,
      '缺原图': r => r.state === '当前缺失',
      '旧链异常': r => r.state === '旧链接冲突',
      '绑定歧义': r => r.state === '绑定冲突',
      '未绑定': r => r.state === '未绑定',
      '已绑定': r => !!r.ref
    }
    let state = Object.hasOwn(tests, q.get('state')) ? q.get('state') : '全部'
    if (!data.events) delete tests['有草稿']
    if (!Object.hasOwn(tests, state)) state = '全部'
    $('#clock').textContent = groups.size + ' 个鱼种 · 每种 1 张封面、5 张知识卡　/　点击图片查看大图' + (writable() ? '或替换' : '')
    stats([
      ['对象存在', count(r => ['存在', '旧链接冲突'].includes(r.state)) + ' / ' + rows.length],
      ['待补封面', count(r => missing(r) && r.role === roles[0]), () => {
        slot.value = roles[0];
        choose('待补图')
      }],
      ['鱼鉴草稿', data.events ? count(r => r.draft) : '待核验', data.events && (() => choose('有草稿'))],
      ['历史异常待复核', data.historical.length, () => location.hash = 'gaps']
    ])
    const panel = el(root, 'div', '', {
        className: 'panel'
      }),
      bar = el(panel, 'div', '', {
        className: 'row bar'
      })
    const tabs = el(bar, 'div', '', {
      className: 'tabs'
    })
    for (const name in tests) el(tabs, 'button', name).onclick = () => choose(name)
    const slot = el(bar, 'select', '', {
      title: '位置',
      className: 'right'
    })
    el(slot, 'option', '全部位置', {
      value: ''
    })
    roles.forEach((value, i) => el(slot, 'option', titles[i], {
      value
    }))
    slot.value = q.get('role') || ''
    const search = el(bar, 'input', '', {
      placeholder: '鱼种 / 拼音',
      type: 'search',
      value: q.get('q') || ''
    })
    const box = el(panel, 'div', '', {
        className: 'scroll'
      }),
      foot = el(panel, 'div', '', {
        className: 'bottom'
      })

    function choose(name) {
      state = name
      for (const tab of tabs.children) tab.className = 'tab' + (tab.textContent === state ? ' sel' : '')
      const params = new URLSearchParams({
        state,
        role: slot.value,
        q: search.value
      })
      history.replaceState(history.state, '', '#species?' + params)
      box.replaceChildren()
      const t = el(box, 'table', '', {
          className: 'matrix'
        }),
        head = el(t, 'tr')
      for (const title of ['鱼种', ...titles]) el(head, 'th', title)
      let n = 0,
        hits = 0
      const norm = s => s.toLowerCase().replaceAll(/\s/g, '')
      for (const [id, map] of groups) {
        const list = Array.from(map.values()),
          name = list[0].name_cn
        if (!norm([id, name, aliases[id] || ''].join(' ')).includes(norm(search.value))) continue
        const match = list.filter(r => (!slot.value || r.role === slot.value) && tests[state](r))
        if (!match.length) continue
        hits += match.length;
        n++
        const tr = el(t, 'tr'),
          a = link(el(tr, 'td'), '', 'species/' + encodeURIComponent(id))
        a.className = 'fishname'
        el(el(a, 'div', name), 'small', list.filter(r => r.ref).length + ' / 6 ›')
        for (const role of roles) {
          const r = map.get(role),
            td = el(tr, 'td')
          if (!r) {
            td.textContent = '待核验';
            continue
          }
          const b = el(td, 'button', '', {
            className: match.includes(r) ? 'thumb' : 'thumb dim',
            title: name + ' · ' + role + ' · ' + r.state
          })
          b.setAttribute('aria-label', b.title)
          if (!r.ref || r.state === '当前缺失') b.classList.add('empty')
          if (r.ref && me.media && r.state !== '当前缺失') {
            const canvas = el(b, 'canvas')
            canvas.dataset.cache = JSON.stringify([id, role, r.ref, r.generation, 192])
            canvas.dataset.src = 'api/v1/media/asset/' + encodeURIComponent(r.ref) + '?size=192'
          } else b.textContent = r.ref && !me.media ? '无媒体权限' : r.state
          if (r.draft || r.state === '旧链接冲突') el(b, 'span', r.draft ? '草稿' : '旧链异常')
          b.dataset.slot = id + '/' + role
          b.onclick = () => {
            history.replaceState({...history.state, slot: b.dataset.slot}, '')
            openSlot(r, list)
          }
        }
      }
      if (!n) el(box, 'p', state === '有草稿' && !data.events ? '未获草稿读取权限' : '暂无匹配记录')
      foot.textContent = n + ' 个鱼种 · ' + hits + ' 个匹配槽位 · 移动网关及实机待核验　'
      link(foot, '历史清单与预检', 'gaps')
      thumbnails(box)
    }
    search.oninput = slot.onchange = () => choose(state)
    choose(state)
  }

  function editor(row, rows = [row]) {
    const dialog = el(document.body, 'dialog', '', {
      className: 'editor'
    })
    dialog.classList.add('guideEditor')
    const head = el(dialog, 'div', '', {
      className: 'head row'
    })
    el(head, 'h2', row.name_cn + ' · ' + titles[roles.indexOf(row.role)])
    el(head, 'span', '', {
      className: 'right'
    })
    const close = el(head, 'button', '关闭', {
      className: 'link'
    })
    const canLeave = () => !busy && (!(dialog.querySelector('input[type=file]')?.files.length || dialog
      .querySelector('input[aria-label]')?.value) || confirm('放弃未保存的修改？'))
    close.onclick = () => {
      if (canLeave()) dialog.close()
    }
    dialog.oncancel = e => {
      if (dialog.classList.contains('comparing')) {
        e.preventDefault()
        dialog.classList.remove('comparing')
        dialog.querySelector('.reviewed button')?.focus()
      } else if (!canLeave()) e.preventDefault()
    }
    for (const [label, delta] of [
        ['上一张', -1],
        ['下一张', 1]
      ]) {
      const next = rows.find(x => x.role === roles[(roles.indexOf(row.role) + delta + 6) % 6])
      if (next) el(head, 'button', label, {
        className: 'link'
      }).onclick = () => {
        if (canLeave()) {
          dialog.close();
          openSlot(next, rows)
        }
      }
    }
    dialog.onclose = () => dialog.remove()
    head.append(close)
    const status = el(dialog, 'p', '加载中…')
    status.setAttribute('role', 'status')
    const split = el(dialog, 'div', '', {
      className: 'split'
    })
    const stage = el(split, 'div', '', {
      className: 'stage'
    })
    const area = el(split, 'div', '', {
      className: 'pad'
    })
    const url = 'asset-history/' + encodeURIComponent(row.id) + '/' + row.role
    let busy = false
    dialog.showModal()
    const alertError = e => {
      status.textContent = e.message || '请求未确认，请重新查看历史';
      status.scrollIntoView({
        block: 'nearest'
      })
    }
    async function refresh(message = '') {
      const data = await get(url)
      dialog.classList.remove('comparing')
      area.replaceChildren()
      status.textContent = data.locked ? '上次回读异常，槽位已锁定，请核对记录' : message
      area.inert = !!data.locked
      const info = el(area, 'div', '', {
        className: 'row'
      })
      el(info, 'span', '鱼鉴图片', {
        className: 'pill mint'
      })
      el(info, 'span', '当前版本 ' + (data.current || '未绑定'), {
        className: 'pill gray'
      })
      link(info, '关联资产 ›', 'assets?kind=guide&species=' + row.id)
      info.lastChild.onclick = e => {
        if (canLeave()) dialog.close();
        else e.preventDefault()
      }
      el(area, 'h3', '使用位置')
      el(area, 'p', titles[roles.indexOf(row.role)] + ' · ' + (data.current ? String(data.current)
        .startsWith('c') ? '旧卡' : '版本绑定' : '未绑定'))
      stage.replaceChildren()
      if (data.current && me.media) {
        const img = el(stage, 'img', '', {
          src: 'api/v1/media/asset/' + data.current + '?size=1600',
          alt: '当前生效图'
        })
        img.onclick = () => zoom(img.src)
        el(stage, 'button', '放大查看').onclick = img.onclick
        img.onload = () => el(info, 'small', img.naturalWidth + ' × ' + img.naturalHeight + ' 预览')
        img.onerror = () => img.replaceWith('当前原图不可读，无法保证回退')
      } else stage.textContent = data.current ? '无媒体权限' : '未绑定，暂无可恢复原图'
      el(area, 'small', row.role + ' · ' + (String(row.ref) === String(data.current) ? row.state + ' · ' +
        (row.reference || '待核验') : '当前指针已更新'))
      if (data.title) el(area, 'strong', data.title, {
        className: 'copy'
      })
      if (data.description) el(area, 'p', data.description, {
        className: 'copy'
      })
      el(area, 'div', '', {
        className: 'line'
      })
      el(area, 'h3', '替换图片')
      const reason = el(area, 'input', '', {
        placeholder: '填写操作原因（必填）',
        maxLength: 150
      })
      reason.setAttribute('aria-label', '操作原因')
      let title, description
      if (data.content_allowed) {
        el(area, 'h3', '随图片发布知识卡文案')
        title = el(area, 'textarea', data.title, { maxLength: 256 })
        description = el(area, 'textarea', data.description, { rows: 8 })
        title.setAttribute('aria-label', '知识卡标题')
        description.setAttribute('aria-label', '知识卡内容 JSON')
      } else if (row.role !== 'COVER_HERO') {
        el(area, 'small', '文案只读，当前权限仅支持换图。')
      }
      const field = el(area, 'input', '', {
        type: 'file',
        accept: 'image/jpeg,image/png,image/webp',
        title: '选择新图片'
      })
      const pick = el(area, 'button', '选择或拖入新图片', {
        className: 'drop'
      })
      pick.onclick = () => field.click()
      el(area, 'small', 'JPG、PNG、WebP · ≤ 10 MiB · ≤ 2400 万像素')
      area.append(reason, field)
      const picture = el(area, 'canvas', '', {
        hidden: true
      })
      async function draw(blob, canvas) {
        const im = await createImageBitmap(blob)
        try {
          if (im.width * im.height > 24000000) throw Error('图片超过 2400 万像素')
          canvas.width = Math.min(im.width, 640)
          canvas.height = Math.max(1, Math.round(canvas.width * im.height / im.width))
          if (canvas.height > 1200) {
            canvas.width = Math.max(1, Math.round(canvas.width * 1200 / canvas.height));
            canvas.height = 1200
          }
          canvas.getContext('2d').drawImage(im, 0, 0, canvas.width, canvas.height)
          canvas.hidden = false
        } finally {
          im.close()
        }
      }
      field.onchange = async () => {
        picture.hidden = true
        const f = field.files[0]
        if (!f) return
        try {
          if (f.size > 10485760) throw Error('文件超过 10 MiB')
          await inspectFile(f)
          await draw(f, picture)
        } catch (e) {
          field.value = '';
          alertError(e)
        }
      }
      pick.ondragover = stage.ondragover = e => e.preventDefault()
      pick.ondrop = stage.ondrop = e => {
        e.preventDefault();
        if (e.dataTransfer.files.length === 1) {
          field.files = e.dataTransfer.files;
          field.onchange()
        }
      }
      async function send(path, content, key) {
        const headers = {
          'X-R323': '1',
          'X-CSRF': data.csrf,
          'Idempotency-Key': key
        }
        if (!(content instanceof FormData)) {
          headers['Content-Type'] = 'application/json';
          content = JSON.stringify(content)
        }
        const r = await fetch(path, {
          method: 'POST',
          headers,
          body: content
        })
        const result = await r.json().catch(() => ({}))
        if (!r.ok) {
          if (r.status === 401) {
            document.body.replaceChildren();
            location.replace('/')
          }
          const text = {
            403: '权限不足或二验失效',
            409: '版本冲突，请重新加载比较',
            413: '图片超过限制',
            415: '格式不支持',
            422: '请检查图片和原因'
          }
          throw Object.assign(Error(result.detail || text[r.status] || '请求未确认，请重新检查历史'), {
            status: r.status
          })
        }
        return result
      }
      async function act(action, target = '') {
        if (busy) return
        busy = true
        try {
          if (!reason.value.trim()) {
            reason.focus();
            throw Error('请先填写操作原因')
          }
          const key = crypto.randomUUID()
          const body = {
            species_id: row.id,
            role: row.role,
            request_id: key,
            expected: data.expected,
            reason: reason.value.trim(),
            target,
            mime: ''
          }
          let payload
          if (action === 'upload') {
            const f = field.files[0],
              ext = {
                'image/jpeg': 'jpg',
                'image/png': 'png',
                'image/webp': 'webp'
              } [f?.type]
            if (!ext || picture.hidden) throw Error('请先选择有效的 JPEG、PNG 或 WebP 图片')
            if (title && (title.value !== data.title || description.value !== data.description)) {
              body.title = title.value
              body.description = description.value
            }
            body.mime = f.type
            payload = new FormData()
            payload.append('meta', JSON.stringify(body))
            payload.append('image', f, 'upload.' + ext)
          } else {
            if (!confirm('我已核对图片及文案，确认' + (action === 'publish' ? '发布' : '回退') + '「' + row.name_cn +
                ' · ' + labels[row.role] + '」？将立即影响线上鱼鉴。')) return
            const publicKey = await send('/auth/write-options', {
              action,
              body
            }, key)
            payload = {
              body,
              credential: await stepUp(publicKey)
            }
          }
          status.textContent = '处理中，请稍候…'
          let result
          try {
            result = await send('/admin/write/v1/' + action, payload, key)
          } catch (e) {
            if (!e.status || e.status >= 500) {
              area.inert = true
              status.textContent = '网络中断或结果未知，正在重新查询，请勿重复提交'
              await refresh('已重新加载，请核对历史和当前版本，不要重复提交')
              render()
              return
            }
            throw e
          }
          const message = result.state === 'DRAFT' ? '已保存草稿，尚未发布' : result.state === 'ACTIVE' ?
            '服务端已生效，版本与图片回读通过。网关可读性与同包显示待核验。' : '已提交，回读异常。请停止操作并核对版本。'
          await refresh(message)
          if (result.state === 'FAILED_AFTER_COMMIT') area.inert = true
          render()
        } catch (e) {
          alertError(e)
        } finally {
          busy = false
        }
      }
      el(area, 'button', '上传并保存草稿', {
        className: 'main'
      }).onclick = () => act('upload')
      el(area, 'button', '重新加载版本').onclick = () => {
        if (canLeave()) refresh().catch(alertError)
      }
      el(area, 'h3', '草稿与可回退版本')
      if (!data.entries.length) el(area, 'p', '暂无草稿或经过核验的历史版本')
      for (const record of data.entries) {
        const a = el(area, 'article')
        el(a, 'strong', record.action === 'publish' ? '待发布草稿' : '历史版本 ' + record.ref)
        el(a, 'p', record.time + ' · ' + record.reason)
        if (record.content) {
          el(a, 'strong', record.content.title)
          el(a, 'p', record.content.description, { className: 'copy' })
        }
        el(a, 'small', 'SHA256 ' + record.sha)
        const canvas = el(a, 'canvas', '', {
          hidden: true
        })
        const preview = el(a, 'button', '核对图片')
        const button = el(a, 'button', record.action === 'publish' ? '确认发布' : '回退至此版本', {
          disabled: true
        })
        preview.onclick = async () => {
          try {
            const {
              image
            } = await get(url + '/' + record.id)
            await draw(new Blob([Uint8Array.from(atob(image), c => c.charCodeAt(0))], {
              type: 'image/webp'
            }), canvas)
            button.disabled = false
            area.querySelector('.reviewed')?.classList.remove('reviewed')
            a.classList.add('reviewed')
            dialog.classList.add('comparing')
            area.scrollTop = 0
          } catch (e) {
            alertError(e)
          }
        }
        button.className = 'main'
        button.onclick = () => act(record.action, record.id)
        el(a, 'button', '返回编辑', {
          className: 'backEdit'
        }).onclick = () => dialog.classList.remove('comparing')
      }
    }
    refresh().catch(alertError)
  }

  function preflight({
    items: rows,
    historical
  }, id) {
    const box = el(root, 'section', '', {
      className: 'preflight'
    })
    el(box, 'h2', '鱼鉴素材预检')
    el(box, 'p', '仅在本机预览，不会上传或发布。对象存在仍需核对解码和手机显示。')
    const filter = el(box, 'select', '', {
      title: '筛选槽位'
    })
    for (const text of ['全部', '当前缺失', '未绑定', '旧链接冲突', '未知', '存在', ...(id ? [] : ['历史'])]) el(filter,
      'option', text)
    const list = el(box, 'div', '', {
      className: 'grid'
    })
    const choose = el(box, 'select', '', {
      title: '单张目标'
    })
    const input = el(box, 'input', '', {
      type: 'file',
      accept: 'image/jpeg,image/png,image/webp',
      title: '单张选图'
    })
    const batch = el(box, 'input', '', {
      type: 'file',
      multiple: true,
      webkitdirectory: true,
      title: '选择素材根目录'
    })
    el(box, 'p', '批量目录结构为 鱼种编号/ROLE.ext，每张不超过 10 MiB、2400 万像素。')
    const result = el(box, 'output')
    const targets = new Map()
    for (const row of rows) {
      if (id && id !== row.id) continue
      const key = row.id + '/' + row.role
      targets.set(key, row)
      el(choose, 'option', row.name_cn + ' · ' + labels[row.role], {
        value: key
      })
    }

    function draw() {
      list.replaceChildren()
      if (filter.value === '历史') {
        el(list, 'p', '仅历史指纹（不在当前已解析绑定中）：' + historical.length + ' 项，实时状态见分页表。');
        for (const h of historical) el(list, 'article', h);
        return
      }
      for (const [key, row] of targets) {
        if (filter.value !== '全部' && filter.value !== row.state && !(filter.value === '未知' && ['无权限',
            '绑定冲突'].includes(row.state))) continue
        const a = el(list, 'article')
        link(a, row.name_cn, 'species/' + row.id)
        el(a, 'div', labels[row.role] + ' · ' + row.state)
        el(a, 'p', key + ' · ' + (row.ref ? (/^c/.test(row.ref) ? '旧卡 ' : '版本 ') + row.ref : '无有效版本'))
        if (row.generation) el(a, 'small', '代次 ' + row.generation)
        if (row.state === '旧链接冲突') el(a, 'p', '原图存在，旧卡链接已被非生效版本占用，手机可能返回 404。')
        if (row.generation) image(a, 'asset', row.ref)
        if (row.state === '当前缺失') el(a, 'p', '无可用前版，需核对原图或审批替换')
        if (writable() && row.state !== '绑定冲突') el(a, 'button', '替换与版本管理').onclick = () => openSlot(row, rows.filter(x => x.id === row.id))
        el(a, 'button', '选择此槽').onclick = () => {
          choose.value = key;
          input.focus()
        }
      }
      if (!list.childElementCount) el(list, 'p', '没有符合条件的槽位')
    }
    filter.onchange = draw
    filter.value = id ? '全部' : '当前缺失'
    draw()
    async function preview(e) {
      const files = Array.from(e.target.files),
        single = choose.value
      e.target.value = ''
      result.replaceChildren()
      const seen = new Set()
      for (const f of files) {
        if (!box.isConnected) return
        const key = e.target === input ? single : f.webkitRelativePath.split('/').slice(1).join('/')
          .replace(/\.(jpe?g|png|webp)$/i, '')
        const a = el(result, 'article', key)
        try {
          if (!/\.(jpe?g|png|webp)$/i.test(f.name) || !targets.has(key) || seen.has(key) ||
            !/^image\/(jpeg|png|webp)$/.test(f.type) || f.size > 10485760) throw Error()
          seen.add(key)
          const bytes = await f.arrayBuffer()
          const header = new Uint8Array(bytes)
          const tag = (at, len) => String.fromCharCode(...header.slice(at, at + len))
          const mime = tag(0, 4) === 'RIFF' && tag(8, 4) === 'WEBP' ? 'image/webp' :
            header[0] === 137 && tag(1, 3) === 'PNG' ? 'image/png' :
            header[0] === 255 && header[1] === 216 && header[2] === 255 ? 'image/jpeg' : ''
          if (mime !== f.type) throw Error()
          if (window.ImageDecoder) {
            const decoder = new ImageDecoder({
              data: bytes,
              type: mime
            })
            try {
              await decoder.tracks.ready
              if (decoder.tracks.selectedTrack.animated) throw Error()
            } finally {
              decoder.close()
            }
          }
          const bitmap = await createImageBitmap(f)
          try {
            if (bitmap.width * bitmap.height > 24000000) throw Error()
            const canvas = el(a, 'canvas')
            canvas.width = 360;
            canvas.height = 240
            const scale = Math.max(360 / bitmap.width, 240 / bitmap.height)
            const w = bitmap.width * scale,
              h = bitmap.height * scale
            canvas.getContext('2d').drawImage(bitmap, (360 - w) / 2, (240 - h) / 2, w, h)
            el(a, 'p', f.type + ' · ' + bitmap.width + ' × ' + bitmap.height + ' · 裁切示意')
            const hash = await crypto.subtle.digest('SHA-256', bytes)
            el(a, 'small', 'SHA256 ' + Array.from(new Uint8Array(hash), x => x.toString(16).padStart(2,
              '0')).join(''))
          } finally {
            bitmap.close()
          }
        } catch {
          el(a, 'p', '预检失败，请检查路径、重复槽位、大小与格式后重选')
        }
      }
    }
    input.onchange = batch.onchange = preview
  }

  const categories = {
    still: '标准鱼体',
    swim: '动态鱼体',
    guide: '鱼鉴素材',
    badge: '成就徽章'
  }
  // Read-only reference index from codex/admin-r35 @ 65b263e, not live media.
  const references = [
    {"kind": "still", "key": "still/bighead_carp", "name": "鳙鱼", "species": "bighead_carp"},
    {"kind": "swim", "key": "swim/bighead_carp", "name": "鳙鱼", "species": "bighead_carp", "depends_on": "still/bighead_carp"},
    {"kind": "still", "key": "still/black_carp", "name": "青鱼", "species": "black_carp"},
    {"kind": "swim", "key": "swim/black_carp", "name": "青鱼", "species": "black_carp", "depends_on": "still/black_carp"},
    {"kind": "still", "key": "still/blunt_snout_bream", "name": "鳊鱼", "species": "blunt_snout_bream"},
    {"kind": "swim", "key": "swim/blunt_snout_bream", "name": "鳊鱼", "species": "blunt_snout_bream", "depends_on": "still/blunt_snout_bream"},
    {"kind": "still", "key": "still/chinese_catfish", "name": "鲶鱼", "species": "chinese_catfish"},
    {"kind": "swim", "key": "swim/chinese_catfish", "name": "鲶鱼", "species": "chinese_catfish", "depends_on": "still/chinese_catfish"},
    {"kind": "still", "key": "still/common_carp", "name": "鲤鱼", "species": "common_carp"},
    {"kind": "swim", "key": "swim/common_carp", "name": "鲤鱼", "species": "common_carp", "depends_on": "still/common_carp"},
    {"kind": "still", "key": "still/crucian_carp", "name": "鲫鱼", "species": "crucian_carp"},
    {"kind": "swim", "key": "swim/crucian_carp", "name": "鲫鱼", "species": "crucian_carp", "depends_on": "still/crucian_carp"},
    {"kind": "still", "key": "still/grass_carp", "name": "草鱼", "species": "grass_carp"},
    {"kind": "swim", "key": "swim/grass_carp", "name": "草鱼", "species": "grass_carp", "depends_on": "still/grass_carp"},
    {"kind": "still", "key": "still/largemouth_bass", "name": "加州鲈", "species": "largemouth_bass"},
    {"kind": "swim", "key": "swim/largemouth_bass", "name": "加州鲈", "species": "largemouth_bass", "depends_on": "still/largemouth_bass"},
    {"kind": "still", "key": "still/mandarin_fish", "name": "鳜鱼", "species": "mandarin_fish"},
    {"kind": "swim", "key": "swim/mandarin_fish", "name": "鳜鱼", "species": "mandarin_fish", "depends_on": "still/mandarin_fish"},
    {"kind": "still", "key": "still/sharpbelly", "name": "白条", "species": "sharpbelly"},
    {"kind": "swim", "key": "swim/sharpbelly", "name": "白条", "species": "sharpbelly", "depends_on": "still/sharpbelly"},
    {"kind": "still", "key": "still/silver_carp", "name": "白鲢", "species": "silver_carp"},
    {"kind": "swim", "key": "swim/silver_carp", "name": "白鲢", "species": "silver_carp", "depends_on": "still/silver_carp"},
    {"kind": "still", "key": "still/snakehead", "name": "黑鱼", "species": "snakehead"},
    {"kind": "swim", "key": "swim/snakehead", "name": "黑鱼", "species": "snakehead", "depends_on": "still/snakehead"},
    {"kind": "still", "key": "still/tilapia", "name": "罗非鱼", "species": "tilapia"},
    {"kind": "swim", "key": "swim/tilapia", "name": "罗非鱼", "species": "tilapia", "depends_on": "still/tilapia"},
    {"kind": "still", "key": "still/topmouth_culter", "name": "翘嘴鲌", "species": "topmouth_culter"},
    {"kind": "swim", "key": "swim/topmouth_culter", "name": "翘嘴鲌", "species": "topmouth_culter", "depends_on": "still/topmouth_culter"},
    {"kind": "still", "key": "still/yellow_catfish", "name": "黄骨鱼", "species": "yellow_catfish"},
    {"kind": "swim", "key": "swim/yellow_catfish", "name": "黄骨鱼", "species": "yellow_catfish", "depends_on": "still/yellow_catfish"},
    {"kind": "still", "key": "still/mud_carp", "name": "鲮鱼", "species": "mud_carp"},
    {"kind": "swim", "key": "swim/mud_carp", "name": "鲮鱼", "species": "mud_carp", "depends_on": "still/mud_carp"},
    {"kind": "still", "key": "still/chinese_hooksnout_carp", "name": "马口鱼", "species": "chinese_hooksnout_carp"},
    {"kind": "swim", "key": "swim/chinese_hooksnout_carp", "name": "马口鱼", "species": "chinese_hooksnout_carp", "depends_on": "still/chinese_hooksnout_carp"},
    {"kind": "still", "key": "still/yellowcheek", "name": "鳡鱼", "species": "yellowcheek"},
    {"kind": "swim", "key": "swim/yellowcheek", "name": "鳡鱼", "species": "yellowcheek", "depends_on": "still/yellowcheek"},
    {"kind": "still", "key": "still/yellowfin_culter", "name": "黄尾鲴", "species": "yellowfin_culter"},
    {"kind": "swim", "key": "swim/yellowfin_culter", "name": "黄尾鲴", "species": "yellowfin_culter", "depends_on": "still/yellowfin_culter"},
    {"kind": "still", "key": "still/redfin_culter", "name": "红眼鳟", "species": "redfin_culter"},
    {"kind": "swim", "key": "swim/redfin_culter", "name": "红眼鳟", "species": "redfin_culter", "depends_on": "still/redfin_culter"},
    {"kind": "badge", "key": "yj_badge_a01", "name": "初次相遇", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_grass_carp", "name": "初获草鱼", "species": "grass_carp", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_bighead_carp", "name": "初获鳙鱼", "species": "bighead_carp", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_silver_carp", "name": "初获白鲢", "species": "silver_carp", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_common_carp", "name": "初获鲤鱼", "species": "common_carp", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_crucian_carp", "name": "初获鲫鱼", "species": "crucian_carp", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_largemouth_bass", "name": "初获加州鲈", "species": "largemouth_bass", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_snakehead", "name": "初获黑鱼", "species": "snakehead", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_yellow_catfish", "name": "初获黄骨鱼", "species": "yellow_catfish", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_black_carp", "name": "初获青鱼", "species": "black_carp", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_tilapia", "name": "初获罗非鱼", "species": "tilapia", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_mandarin_fish", "name": "初获鳜鱼", "species": "mandarin_fish", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_topmouth_culter", "name": "初获翘嘴鲌", "species": "topmouth_culter", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_blunt_snout_bream", "name": "初获鳊鱼", "species": "blunt_snout_bream", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_chinese_catfish", "name": "初获鲶鱼", "species": "chinese_catfish", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_mud_carp", "name": "初获鲮鱼", "species": "mud_carp", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_sharpbelly", "name": "初获白条", "species": "sharpbelly", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_chinese_hooksnout_carp", "name": "初获马口鱼", "species": "chinese_hooksnout_carp", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_yellowcheek", "name": "初获鳡鱼", "species": "yellowcheek", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_yellowfin_culter", "name": "初获黄尾鲴", "species": "yellowfin_culter", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a02_redfin_culter", "name": "初获红眼鳟", "species": "redfin_culter", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a04", "name": "三种相遇", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a05", "name": "五鱼收藏画", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a06", "name": "十鱼动态水境", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a07", "name": "十五种相遇", "series": "A"},
    {"kind": "badge", "key": "yj_badge_a08", "name": "二十鱼纪念册", "series": "A"},
    {"kind": "badge", "key": "yj_badge_b01", "name": "同种最长", "series": "B"},
    {"kind": "badge", "key": "yj_badge_b02", "name": "同种最重", "series": "B"},
    {"kind": "badge", "key": "yj_badge_b03", "name": "个人最长", "series": "B"},
    {"kind": "badge", "key": "yj_badge_b04", "name": "个人最重", "series": "B"},
    {"kind": "badge", "key": "yj_badge_b05", "name": "长度里程碑", "series": "B"},
    {"kind": "badge", "key": "yj_badge_b06", "name": "重量里程碑", "series": "B"},
    {"kind": "badge", "key": "yj_badge_b07", "name": "年度同种最长", "series": "B"},
    {"kind": "badge", "key": "yj_badge_b08", "name": "年度同种最重", "series": "B"},
    {"kind": "badge", "key": "yj_badge_b03_b04", "name": "个人双破", "series": "B"},
    {"kind": "badge", "key": "yj_badge_t01", "name": "四大家鱼", "series": "T"},
    {"kind": "badge", "key": "yj_badge_t02", "name": "鲫鲤相逢", "series": "T"},
    {"kind": "badge", "key": "yj_badge_t04", "name": "两道银光", "series": "T"},
    {"kind": "badge", "key": "yj_badge_t05", "name": "斑影三重奏", "series": "T"},
    {"kind": "badge", "key": "yj_badge_t06", "name": "须影成双", "series": "T"},
    {"kind": "badge", "key": "yj_badge_t07", "name": "侧影成双", "series": "T"},
    {"kind": "badge", "key": "yj_badge_t08", "name": "水边老朋友", "series": "T"},
    {"kind": "badge", "key": "yj_badge_t20", "name": "夜色里的相遇", "series": "T"},
    {"kind": "badge", "key": "yj_badge_t21", "name": "一城三鱼", "series": "T"},
    {"kind": "badge", "key": "yj_badge_t18", "name": "湖库来客", "series": "T"},
    {"kind": "badge", "key": "yj_badge_c01", "name": "初记一水", "series": "C"},
    {"kind": "badge", "key": "yj_badge_c02", "name": "三水相逢", "series": "C"},
    {"kind": "badge", "key": "yj_badge_c03", "name": "五水足迹", "series": "C"},
    {"kind": "badge", "key": "yj_badge_c04", "name": "城市足迹", "series": "C"},
    {"kind": "badge", "key": "yj_badge_c05", "name": "跨越山河", "series": "C"},
    {"kind": "badge", "key": "yj_badge_c06", "name": "同鱼异水", "series": "C"},
    {"kind": "badge", "key": "yj_badge_c07", "name": "一水五鱼", "series": "C"},
    {"kind": "badge", "key": "yj_badge_c08", "name": "重返故地", "series": "C"},
    {"kind": "badge", "key": "yj_badge_d01_10", "name": "第10条鱼获", "series": "D"},
    {"kind": "badge", "key": "yj_badge_d01_50", "name": "第50条鱼获", "series": "D"},
    {"kind": "badge", "key": "yj_badge_d01_100", "name": "第100条鱼获", "series": "D"},
    {"kind": "badge", "key": "yj_badge_d01_500", "name": "第500条鱼获", "series": "D"},
    {"kind": "badge", "key": "yj_badge_d01_1000", "name": "第1000条鱼获", "series": "D"},
    {"kind": "badge", "key": "yj_badge_d02", "name": "水边的日子", "series": "D"},
    {"kind": "badge", "key": "yj_badge_d03", "name": "四季有鱼", "series": "D"},
    {"kind": "badge", "key": "yj_badge_d04", "name": "四季相伴", "series": "D"},
    {"kind": "badge", "key": "yj_badge_d05", "name": "周年之约", "series": "D"},
    {"kind": "badge", "key": "yj_badge_d06", "name": "久别重逢", "series": "D"},
    {"kind": "badge", "key": "yj_badge_e01", "name": "双喜临门", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e02", "name": "今日有缘", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e03", "name": "一日五鱼", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e06", "name": "初遇新高", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e07", "name": "老友新高", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e08", "name": "圆满一刻", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_grass_carp", "name": "一鱼双破 · 草鱼", "species": "grass_carp", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_bighead_carp", "name": "一鱼双破 · 鳙鱼", "species": "bighead_carp", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_silver_carp", "name": "一鱼双破 · 白鲢", "species": "silver_carp", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_common_carp", "name": "一鱼双破 · 鲤鱼", "species": "common_carp", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_crucian_carp", "name": "一鱼双破 · 鲫鱼", "species": "crucian_carp", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_largemouth_bass", "name": "一鱼双破 · 加州鲈", "species": "largemouth_bass", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_snakehead", "name": "一鱼双破 · 黑鱼", "species": "snakehead", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_yellow_catfish", "name": "一鱼双破 · 黄骨鱼", "species": "yellow_catfish", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_black_carp", "name": "一鱼双破 · 青鱼", "species": "black_carp", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_tilapia", "name": "一鱼双破 · 罗非鱼", "species": "tilapia", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_mandarin_fish", "name": "一鱼双破 · 鳜鱼", "species": "mandarin_fish", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_topmouth_culter", "name": "一鱼双破 · 翘嘴鲌", "species": "topmouth_culter", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_blunt_snout_bream", "name": "一鱼双破 · 鳊鱼", "species": "blunt_snout_bream", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_chinese_catfish", "name": "一鱼双破 · 鲶鱼", "species": "chinese_catfish", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_mud_carp", "name": "一鱼双破 · 鲮鱼", "species": "mud_carp", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_sharpbelly", "name": "一鱼双破 · 白条", "species": "sharpbelly", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_chinese_hooksnout_carp", "name": "一鱼双破 · 马口鱼", "species": "chinese_hooksnout_carp", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_yellowcheek", "name": "一鱼双破 · 鳡鱼", "species": "yellowcheek", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_yellowfin_culter", "name": "一鱼双破 · 黄尾鲴", "species": "yellowfin_culter", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_redfin_culter", "name": "一鱼双破 · 红眼鳟", "species": "redfin_culter", "series": "E"},
    {"kind": "badge", "key": "yj_badge_e05_neutral", "name": "一鱼双破 · 中性回退", "series": "E"}
  ]
  async function loadInventory() {
    const [data, journal] = await Promise.all([get('slots'), writable() ? get('asset-journal').catch(() =>
      null) : null])
    data.events = journal?.items
    if (journal?.truncated) data.notice = '只列出最近 500 次操作。更早的草稿和历史版本请在对应图片中查看。'
    if (writable() && !journal) data.notice = '未能读取发布记录，请进入对应图片核对草稿与历史版本。'
    const pending = new Set(data.events?.filter(e => e.pending).map(e => e.key))
    for (const row of data.items) row.draft = pending.has(row.id + '/' + row.role)
    return data
  }
  async function stepUp(publicKey) {
    publicKey.challenge = Uint8Array.from(atob(publicKey.challenge.replaceAll('-', '+').replaceAll('_',
      '/')), c => c.charCodeAt(0))
    const c = await navigator.credentials.get({
        publicKey
      }),
      response = {}
    for (const k of ['clientDataJSON', 'authenticatorData', 'signature', 'userHandle'])
      if (c.response[k]) response[k] = btoa(String.fromCharCode(...new Uint8Array(c.response[k])))
        .replaceAll('+', '-').replaceAll('/', '_').replace(/=+$/, '')
    return {
      id: c.id,
      rawId: c.id,
      type: c.type,
      response
    }
  }
  function assetPage(data, q) {
    const all = references.map(meta => ({key: meta.key, meta}))
    for (const row of data.items) all.push({
      key: row.id + '/' + row.role,
      meta: {
        kind: 'guide',
        name: row.name_cn + ' · ' + titles[roles.indexOf(row.role)],
        species: row.id
      },
      draft: row.draft,
      row
    })
    let category = Object.hasOwn(categories, q.get('kind')) ? q.get('kind') : 'guide'
    const panel = el(root, 'div', '', {
      className: 'panel'
    })
    const controls = el(panel, 'div', '', {
      className: 'row bar'
    })
    const search = el(controls, 'input', '', {
      placeholder: '名称 / ID',
      value: q.get('q') || ''
    })
    const series = el(controls, 'select', '', {
      title: '系列'
    })
    for (const value of ['', 'A', 'B', 'T', 'C', 'D', 'E']) el(series, 'option', value || '全部系列', {
      value
    })
    const fish = el(controls, 'select', '', {
      title: '关联鱼种'
    })
    el(fish, 'option', '全部鱼种', {
      value: ''
    })
    for (const [value, name] of new Map(data.items.map(r => [r.id, r.name_cn]))) el(fish, 'option', name, {
      value
    })
    fish.value = q.get('species') || ''
    const draft = el(el(controls, 'label', '仅草稿 '), 'input', '', {
      type: 'checkbox'
    })
    const summary = el(panel, 'small', '', {
      className: 'bar'
    })
    const grid = el(panel, 'div', '', {
      className: 'gallery'
    })
    series.value = category === 'badge' ? q.get('series') || '' : ''
    draft.checked = !!data.events && category === 'guide' && q.has('draft')

    function draw() {
      root.querySelector('.stats')?.remove()
      grid.replaceChildren()
      draft.parentElement.hidden = !data.events || category !== 'guide'
      if (category !== 'guide') draft.checked = false
      if (category !== 'badge') series.value = ''
      const rows = all.filter(({
          key,
          meta: m,
          draft: d
        }) => (m.kind !== 'badge' || !series.value || m.series === series.value) && (!fish.value || m.species === fish.value) &&
        (m.kind !== 'guide' || !draft.checked || d) && [m.name, key, aliases[m.species] || ''].join(' ').toLowerCase().includes(
          search.value.toLowerCase()))
      stats(Object.entries(categories).map(([k, v]) => [v + (k === 'guide' ? '' : ' · 目录'), rows.filter(
        x => x.meta.kind === k).length, () => {
        category = k;
        draw()
      }]))
      root.prepend(root.lastChild)
      const selected = Object.keys(categories).indexOf(category)
      root.querySelectorAll('.stat')[selected]?.classList.add('sel')
      const params = new URLSearchParams({
        kind: category,
        species: fish.value,
        series: series.value,
        q: search.value
      })
      if (draft.checked) params.set('draft', '1')
      history.replaceState(history.state, '', '#assets?' + params)
      const list = rows.filter(x => x.meta.kind === category)
      summary.textContent = categories[category] + ' · ' + list.length + (category === 'guide'
        ? ' 个槽位' + (data.events ? '　/　草稿 ' + list.filter(i => i.draft).length : '')
        : ' 项参考目录，仅显示名称与依赖，未连接线上原图，不能发布')
      series.hidden = category !== 'badge'
      grid.classList.toggle('wide', category === 'guide')
      for (const item of list) {
        const {
          row,
          meta: m
        } = item
        if (!row) {
          const ref = el(grid, 'article', '', {className:'tile refEntry'})
          el(ref, 'strong', m.name)
          el(ref, 'small', m.key)
          el(ref, 'p', m.depends_on ? '依赖 ' + m.depends_on : m.series ? m.series + ' 系列' : '标准鱼体')
          if (m.species) link(ref, '查看关联鱼鉴', 'species?q=' + encodeURIComponent(m.species))
          continue
        }
        const a = el(grid, 'button', '', {className: 'tile', title: item.key})
        const src = row.ref && row.state !== '当前缺失' && me.media ? 'api/v1/media/asset/' +
          encodeURIComponent(row.ref) + '?size=192' : ''
        if (src) el(a, 'img', '', {
          src,
          loading: 'lazy',
          alt: m.name
        })
        else el(a, 'span', !me.media && row.ref ? '无媒体权限' : row.state, {
          className: 'placeholder'
        })
        if (item.draft) el(a, 'span', '草稿', {
          className: 'pill blue'
        })
        const label = el(a, 'div', m.name)
        el(label, 'b', item.draft ? '有草稿' : row.state)
        a.onclick = () => {
          history.replaceState({
            ...history.state,
            scroll: scrollY,
            asset: item.key
          }, '')
          if (row) openSlot(row, data.items.filter(r => r.id === row.id))

        }
      }
      if (!list.length) el(grid, 'p', '无匹配素材')
    }
    controls.oninput = draw;
    draw()
    const origin = Array.from(grid.children).find(el => el.title === history.state?.asset)
    if (origin) {
      scrollTo(0, history.state.scroll);
      origin.focus({
        preventScroll: true
      })
    }
  }

  function eventPage(data) {
    const panel = el(root, 'div', '', {
      className: 'panel records'
    })
    const bar = el(panel, 'div', '', {
      className: 'row bar'
    })
    const input = el(bar, 'input', '', {
      placeholder: '搜索对象 / 原因'
    })
    const pending = el(el(bar, 'label', '仅待发布 '), 'input', '', {
      type: 'checkbox'
    })
    const box = el(panel, 'div', '', {
      className: 'scroll'
    })

    function draw() {
      box.replaceChildren()
      const t = el(box, 'table'),
        head = el(t, 'tr')
      for (const title of ['对象', '操作', '时间', '操作人', '版本', '原因', '回读']) el(head, 'th', title)
      for (const e of data.events || []) {
        const row = data.items.find(r => r.id + '/' + r.role === e.key)
        const label = row ? row.name_cn + ' · ' + titles[roles.indexOf(row.role)] : e.key
        if (![e.key, label, e.reason].join(' ').includes(input.value) || pending.checked && !e.pending) continue
        const tr = el(t, 'tr'), btn = el(el(tr, 'td'), 'button', label, {disabled: !row})
        if (row) btn.onclick = () => openSlot(row, data.items.filter(r => r.id === row.id))
        const action = {upload: '草稿', publish: '发布', restore: '回退'}[e.action]
        for (const val of [action || e.action, e.time, e.actor, (e.before ?? '—') + ' → ' + (e.after ??
            '—'), e.reason, e.result || (e.pending ? '待发布' : '待核验')
          ]) el(tr, 'td', val)
      }
      if (!t.rows[1]) el(box, 'p', data.events ? '暂无记录' : '记录读取失败，请刷新重试')
    }
    bar.oninput = draw;
    draw()
  }

  function businessList(type, rows) {
    const users = type === 'users'
    const panel = el(root, 'div', '', {
      className: 'panel records'
    })
    panel.append(form)
    const t = el(el(panel, 'div', '', {
        className: 'scroll'
      }), 'table'),
      head = el(t, 'tr')
    const cols = users ? ['用户', '鱼获数', '最近鱼获', '注册日期', '状态', '操作'] : ['鱼获示意', '鱼种', '所属用户', '长度 / 重量', '时间',
      '处理状态', '操作'
    ]
    for (const name of cols) el(head, 'th', name)
    for (const row of rows) {
      const tr = el(t, 'tr'),
        path = type + '/' + encodeURIComponent(row.id)
      if (users) {
        const user = link(el(tr, 'td'), '', path)
        user.className = 'row'
        if (row.avatar && me.media) el(user, 'img', '', {
          src: 'api/v1/media/avatar/' + encodeURIComponent(row.id) + '?size=192',
          loading: 'lazy',
          className: 'avatar',
          alt: '头像'
        })
        else el(user, 'span', row.nickname?.[0] || '—', {
          className: 'avatar'
        })
        const name = el(user, 'div', row.nickname || '—')
        el(name, 'small', row.id)
        for (const v of [row.catches, row.latest_at ? date(row.latest_at) : '—', date(row.created_at)]) el(
          tr, 'td', v)
        el(el(tr, 'td'), 'span', row.disabled ? '已停用' : '正常', {
          className: 'pill ' + (row.disabled ? 'red' : 'mint')
        })
      } else {
        const pic = link(el(tr, 'td'), '', path)
        if (row.photo && me.media) el(pic, 'img', '', {
          src: 'api/v1/media/catch/' + encodeURIComponent(row.id) + '?size=192',
          loading: 'lazy',
          className: 'mini',
          alt: '主图不可读'
        })
        else el(pic, 'span', row.photo ? '无权限' : '缺图', {
          className: 'mini gray'
        })
        const species = el(tr, 'td')
        if (row.species_id) link(species, row.species_name || row.species_id, 'species/' +
          encodeURIComponent(row.species_id))
        else species.textContent = row.species_name || '待识别'
        link(el(tr, 'td'), row.user_id, 'users/' + encodeURIComponent(row.user_id))
        el(tr, 'td', (row.length_cm ?? '—') + ' cm · ' + (row.weight_kg ?? '—') + ' kg')
        el(tr, 'td', date(row.captured_at));
        el(tr, 'td', row.bside_status || '待核验')
      }
      link(el(tr, 'td'), users ? '查看档案 ›' : '查看详情 ›', path)
    }
    el(panel, 'div', rows.length ? '本页 ' + rows.length + ' 条记录' : '暂无记录', {
      className: 'bottom'
    })
  }
  async function businessDialog(type, id, row, current) {
    const users = type === 'users'
    const d = el(root, 'dialog', '', {
      className: users ? 'profile' : 'profile caught'
    })
    const head = el(d, 'div', '', {
      className: 'head row'
    })
    el(head, 'h2', (users ? '用户档案' : '鱼获详情') + ' · ' + id)
    const split = users ? d : el(d, 'div', '', {
      className: 'split'
    })
    const stage = users ? null : el(split, 'div', '', {
      className: 'stage'
    })
    const body = el(split, 'div', '', {
      className: 'pad'
    })
    let dirty = false
    d.oninput = () => dirty = true
    const leave = () => !dirty || confirm('放弃未保存的修改？')

    function back() {
      if (!leave()) return
      if (history.state?.prior) history.back()
      else location.hash = type
    }
    d.oncancel = e => {
      e.preventDefault();
      back()
    }
    el(head, 'button', '关闭', {
      className: 'right link'
    }).onclick = back
    d.showModal()
    if (users) {
      const info = el(body, 'div', '', {
        className: 'row'
      })
      el(info, 'span', row.nickname?.[0] || '—', {
        className: 'avatar'
      })
      el(info, 'b', row.nickname || '—')
      el(info, 'span', row.disabled ? '已停用' : '正常', {
        className: 'pill ' + (row.disabled ? 'red' : 'mint')
      })
      el(info, 'small', '注册于 ' + date(row.created_at) + ' · 模型改进授权 ' + show('consent', row.consent), {
        className: 'right'
      })
      el(body, 'div', '累计 ' + row.catches + ' 条鱼获　·　' + row.species_count + ' 个鱼种　·　最长记录 ' + (row
        .longest ?? '—') + ' cm', {
        className: 'note gray'
      })
      link(body, '关联鱼获', 'catches?user_id=' + encodeURIComponent(id))
      const related = el(body, 'div', '', {
        className: 'row'
      })
      if (!row.catches) el(related, 'p', '暂无鱼获')
      else get('catches?limit=6&user_id=' + encodeURIComponent(id)).then(data => {
        if (current !== seq) return
        for (const item of data.items) link(related, (item.species_name || '待识别') + ' · ' + (item
          .length_cm ?? '—') + ' cm', 'catches/' + item.id)
      }).catch(() => el(related, 'p', '关联鱼获读取失败'))
    } else {
      const pair = el(body, 'div', '', {
        className: 'pair'
      })
      for (const [kind, k] of [
          ['catch', 'photo'],
          ['bside', 'bside']
        ]) {
        const area = el(pair, 'div', names[k])
        if (row[k] && me.media) {
          const img = el(area, 'img', '', {
            src: 'api/v1/media/' + kind + '/' + encodeURIComponent(id) + '?size=640',
            alt: '图片不可读'
          })
          const display = () => {
            stage.replaceChildren();
            el(stage, 'img', '', {
              src: img.src.replace('size=640', 'size=1600'),
              alt: names[k]
            }).onclick = e => zoom(e.target.src)
          }
          img.onclick = display
          if (kind === 'catch') display()
        } else el(area, 'div', row[k] ? '无权限' : '缺图', {
          className: 'note gray'
        })
      }
      if (!stage.children.length) stage.textContent = row.photo ? '无媒体权限' : '缺图 · 无鱼获主图'
      const info = el(body, 'div', '', {
        className: 'row note gray'
      })
      el(info, 'b', row.species_name || '待识别')
      el(info, 'span', (row.length_cm ?? '—') + ' cm · ' + (row.weight_kg ?? '—') + ' kg · ' + date(row
        .captured_at) + ' · B 面 ' + (row.bside_status || '待核验'))
      link(info, '用户档案 · ' + row.user_id, 'users/' + encodeURIComponent(row.user_id))
      if (row.species_id) link(info, '关联鱼鉴', 'species/' + encodeURIComponent(row.species_id))
      el(body, 'p', '无获准地点数据')
    }
    el(body, 'div', '', {
      className: 'line'
    })
  }

  async function dashboard(data, current) {
    el($('#tools'), 'button', '进入鱼鉴 →', {
      className: 'main'
    }).onclick = () => location.hash = 'species'
    const inv = document.documentElement.dataset.preflight ? await loadInventory().catch(() => null) :
      null
    if (seq !== current) return
    if (inv?.notice) el(root, 'p', inv.notice)
    const jump = url => () => location.hash = url
    const drafts = inv?.events ? inv.items.filter(r => r.draft).length : '待核验'
    stats([
      ['用户', data.users, jump('users')],
      ['有效鱼获', data.catches, jump('catches')],
      ['已绑定素材', data.active_slots, jump('species?state=已绑定')],
      ['鱼鉴草稿', drafts, inv?.events && jump('species?state=有草稿')]
    ])
    const panel = el(root, 'div', '', {
      className: 'panel bar'
    })
    el(panel, 'h2', '待办事项');
    panel.classList.add('todos')
    for (const [state, role] of [
        ['待补图', 'COVER_HERO'],
        ['缺原图', ''],
        ['旧链异常', ''],
        ['绑定歧义', ''],
        ['未绑定', '']
      ]) {
      const matches = inv?.items.filter(r => role ? r.role === role && ['当前缺失', '未绑定'].includes(r.state) :
        r.state === ({
          '缺原图': '当前缺失',
          '旧链异常': '旧链接冲突',
          '绑定歧义': '绑定冲突'
        } [state] || state))
      link(el(panel, 'p'), (role ? '封面待补' : state) + ' · ' + (matches?.length ?? '待核验'), 'species?' +
        new URLSearchParams({
          state,
          role
        }))
    }
    if (inv?.events) link(el(panel, 'p'), '草稿待发布 · ' + drafts, 'species?state=有草稿')
    link(el(panel, 'p'), '历史清单 · ' + (data.historical ?? '待核验'), 'gaps')
    if (inv) el(root, 'p', '此处为后台绑定状态。手机端图片还需通过移动网关读取。')
    cards({
      ready: data.ready,
      species: data.species,
      sampled_at: data.sampled_at,
      origin: data.origin
    })
  }

  function restorePosition() {
    const state = history.state
    scrollTo(0, state?.scroll || 0)
    if (!state) return
    $('.scroll')?.scrollTo(state.left || 0, state.box || 0)
    if (state.slot) {
      const thumb = Array.from(root.querySelectorAll('.thumb')).find(b => b.dataset.slot === state.slot)
      if (thumb) return thumb.focus({preventScroll: true})
    }
    Array.from(root.querySelectorAll('a')).find(a => a.getAttribute('href') === state.focus)?.focus({
      preventScroll: true
    })
  }
  async function render() {
    disposeImages()
    const current = ++seq, requestedHash = location.hash
    thumbCache.clear()
    const [path, search] = (location.hash.slice(1) || 'species').split('?'), [type, id] = path.split('/'),
      q = new URLSearchParams(search)
    if (!Object.hasOwn(menu, type) || !/^\w+(\/[\w.-]+)?$/.test(path) || id === '..' || id === '.')
    return location.replace('#overview')
    if ((type === 'events' && !writable()) || (type === 'assets' && !document.documentElement.dataset.preflight))
      return location.replace('#species')
    $('nav').replaceChildren();
    root.before(form)
    form.replaceChildren()
    root.textContent = '加载中…'
    for (const [k, t] of Object.entries(menu)) {
      if (k === 'events' && !writable()) continue
      if (k === 'assets' && !document.documentElement.dataset.preflight) continue
      const group = {
        overview: '运营概览',
        species: '内容管理',
        users: '业务数据'
      } [k]
      if (group) el($('nav'), 'small', group)
      const a = link($('nav'), t, k);
      a.prepend(icon(Object.keys(menu).indexOf(k)))
      if (k === type) a.setAttribute('aria-current', 'page')
    }
    $('#crumb').textContent = '渔见管理后台　 /　 ' + menu[type]
    $('#tools').replaceChildren()
    $('h1').textContent = menu[type] + (id && !['users','catches'].includes(type) ? '详情' : '')
    form.className = 'row';
    form.onsubmit = null
    if (!id) filters(type, q)
    try {
      const matrixMode = type === 'species' && !id && document.documentElement.dataset.preflight
      const business = ['users', 'catches'].includes(type)
      const params = new URLSearchParams(q)
      params.delete('flag')
      const [identity, data] = await Promise.all([get('me'), matrixMode || ['assets','events'].includes(type)
        ? loadInventory() : get(path + '?' + params)])
      if (seq !== current || requestedHash !== location.hash) return
      me = identity;
      $('#account').textContent = me.account;
      $('#rev').textContent = me.revision
      $('#clock').textContent = ({
        overview:'今日待办与内容进度',
        assets:'鱼鉴图片可查看版本，鱼体和徽章仅供查阅目录',
        users:'点击昵称查看用户档案和关联鱼获',
        events:'查看鱼鉴草稿、发布与回退记录'
      })[type] || '北京时间 · ' + date(Date.now());
      root.replaceChildren()
      if ((matrixMode || type === 'assets' || type === 'events') && data.notice) el(root, 'p', data.notice)
      if (matrixMode) {
        matrix(data, q);
        restorePosition();
        return
      }
      if (type === 'assets') return assetPage(data, q)
      if (type === 'events') return eventPage(data)
      if (type === 'overview') await dashboard(data, current)
      else if (id && business) {
        await businessDialog(type, id, data, current);
        return
      } else if (id) {
        el(root, 'button', '返回列表').onclick = () => {
          if (history.state?.prior) history.back();
          else location.hash = type
        }
        const {
          versions,
          slots,
          ...row
        } = data;
        cards(row)
        if (slots) {
          cards(slots, true);
          table(versions, 'versions')
        }
      } else {
        if (type === 'catches') {
          $('#clock').textContent = '无地点权限 · 已隐藏地点检索'
        }
        if (business) {
          businessList(type, data.items)
        } else table(data.items, type)
        const offset = Number(q.get('cursor') || 0)
        if (offset) {
          q.set('cursor', Math.max(0, offset - Number(q.get('limit') || 20)));
          link(root, '上一页', type + '?' + q)
        }
        if (data.next != null) {
          q.set('cursor', data.next);
          link(root, '下一页', type + '?' + q)
        }
      }
      if (document.documentElement.dataset.preflight && (type === 'gaps' || (type === 'species' && id))) {
        const rows = await get('slots' + (id ? '?species=' + encodeURIComponent(id) : ''))
        if (seq !== current) return
        preflight(rows, id)
        if (!id) root.prepend(root.lastChild)
        else if (type === 'species') {
          const bar = el(root, 'div', '', {className:'row bar'})
          link(bar, '查看此鱼种六张图片', 'assets?kind=guide&species=' + encodeURIComponent(id))
          root.prepend(bar)
        }
      }
      restorePosition()
    } catch (e) {
      if (seq === current) {
        root.textContent = e.message + ' ';
        el(root, 'button', '重试').onclick = render
      }
    }
  }
  document.addEventListener('click', e => {
    const a = e.target.closest('a')
    if (a) history.replaceState({
      ...history.state,
      scroll: scrollY,
      box: $('.scroll')?.scrollTop,
      left: $('.scroll')?.scrollLeft,
      slot: a.closest('.guideEditor') ? history.state?.slot : null,
      focus: a.getAttribute('href')
    }, '')
  })
  window.onhashchange = e => {
    if (!history.state) history.replaceState({
      prior: true
    }, '');
    render()
  }
  window.onpagehide = () => {
    disposeImages();
    thumbCache.clear();
    document.querySelectorAll('dialog').forEach(d => d.remove());
    root.replaceChildren();
    $('#account').textContent = ''
  }
  window.onpageshow = e => {
    if (e.persisted) location.reload()
  }
  $('#logout').onclick = async () => {
    ++seq;
    window.onhashchange = null;
    document.body.textContent = '已清除页面，正在退出…'
    try {
      const r = await fetch('logout', {
        method: 'POST',
        headers: {
          'X-R32-Action': 'logout'
        }
      });
      if (!r.ok) throw Error()
      document.body.textContent = '已退出预览。Google 会话仍有效。'
    } catch {
      document.body.textContent = '请关闭本机代理并关闭页面。'
    }
  }
  render()
})()
