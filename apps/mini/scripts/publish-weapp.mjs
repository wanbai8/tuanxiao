#!/usr/bin/env node
/**
 * 微信小程序 CI 上传（需在微信公众平台配置上传密钥）。
 *
 * 环境变量：
 *   WX_PRIVATE_KEY  密钥路径，默认 <repo>/config/private.wx654cad5cc16b9668.key
 *   WX_VERSION      版本号，默认 package.json version + 上海时间戳
 *   WX_DESC         上传说明
 *   WX_ROBOT        可选，CI 机器人编号 1-30
 */
import { existsSync, readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import ci from 'miniprogram-ci'

const miniRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const repoRoot = resolve(miniRoot, '../..')
const pkg = JSON.parse(readFileSync(resolve(miniRoot, 'package.json'), 'utf8'))
const projectConfig = JSON.parse(readFileSync(resolve(miniRoot, 'project.config.json'), 'utf8'))

const privateKeyPath =
  process.env.WX_PRIVATE_KEY ||
  process.env.WX_UPLOAD_KEY ||
  resolve(repoRoot, 'config/private.wx654cad5cc16b9668.key')

function shanghaiBuildNumber(date = new Date()) {
  const parts = new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).formatToParts(date)
  const get = (type) => parts.find((part) => part.type === type)?.value ?? '00'
  return `${get('year')}${get('month')}${get('day')}${get('hour')}${get('minute')}`
}

const baseVersion = pkg.version || '0.1.0'
const version = process.env.WX_VERSION || `${baseVersion}.${shanghaiBuildNumber()}`
const desc =
  process.env.WX_DESC ||
  `团效助手 ${version} · ${new Date().toISOString().slice(0, 19).replace('T', ' ')}`

const robot = process.env.WX_ROBOT ? Number(process.env.WX_ROBOT) : undefined
const miniprogramRoot = (projectConfig.miniprogramRoot || 'dist/build/mp-weixin/').replace(/\/$/, '')
const distAppJson = resolve(miniRoot, miniprogramRoot, 'app.json')

if (!existsSync(privateKeyPath)) {
  console.error(`[publish-weapp] 未找到上传密钥: ${privateKeyPath}`)
  console.error('请设置 WX_PRIVATE_KEY 或把密钥放到 config/private.wx654cad5cc16b9668.key')
  process.exit(1)
}

if (!existsSync(distAppJson)) {
  console.error(`[publish-weapp] 构建产物未就绪: ${distAppJson}`)
  console.error('[publish-weapp] 请先执行: npm run build:miniapp:prod')
  process.exit(1)
}

const project = new ci.Project({
  appid: projectConfig.appid,
  type: 'miniProgram',
  projectPath: miniRoot,
  privateKeyPath,
  ignores: [
    'node_modules/**/*',
    'src/**/*',
    'scripts/**/*',
    'unpackage/**/*',
    'dist/build/h5/**/*',
    'dist/dev/**/*',
  ],
})

console.log(`[publish-weapp] appid=${projectConfig.appid} version=${version}`)
console.log(`[publish-weapp] desc=${desc}`)
console.log(`[publish-weapp] miniprogramRoot=${miniprogramRoot}`)

const uploadOptions = {
  project,
  version,
  desc,
  setting: {
    es6: true,
    es7: true,
    minify: true,
    minifyJS: true,
    minifyWXML: true,
    minifyWXSS: true,
  },
  onProgressUpdate: (msg) => {
    if (msg && typeof msg === 'string') console.log(`[upload] ${msg}`)
  },
}

if (robot && !Number.isNaN(robot)) {
  uploadOptions.robot = robot
}

try {
  const result = await ci.upload(uploadOptions)
  console.log('[publish-weapp] 上传成功')
  if (result?.subPackageInfo) {
    console.log(JSON.stringify(result.subPackageInfo, null, 2))
  }
} catch (err) {
  console.error('[publish-weapp] 上传失败:', err instanceof Error ? err.message : err)
  process.exit(1)
}
