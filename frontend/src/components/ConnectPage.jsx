import { useEffect, useState } from 'react'
import { getConnectStatus } from '../api.js'

// Step-by-step helper that shows, live, whether the ESP32 has found this laptop and is sending data.
function Step({ n, done, waiting, title, children }) {
  return (
    <li className={`step ${done ? 'done' : waiting ? 'waiting' : ''}`}>
      <span className="step-n" aria-hidden="true">{done ? '✓' : n}</span>
      <div>
        <b>{title}</b> {done ? <span className="tag ok-tag">done</span> : waiting ? <span className="tag">waiting…</span> : null}
        <div className="step-body">{children}</div>
      </div>
    </li>
  )
}

const secondsAgo = (stamp, now) => (Date.parse(now.replace(' ', 'T')) - Date.parse(stamp.replace(' ', 'T'))) / 1000

export default function ConnectPage() {
  const [st, setSt] = useState(null)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    const load = () => getConnectStatus().then((d) => { setSt(d); setError('') }).catch((e) => setError(e.message))
    load()
    const t = setInterval(load, 2000)
    return () => clearInterval(t)
  }, [])

  if (error) return <p className="card warn">{error}</p>
  if (!st) return <p className="muted">Loading…</p>

  const online = st.devices.filter((d) => secondsAgo(d.last_seen, st.server_time) < 30)
  const found = st.discovery.length > 0 || st.devices.length > 0
  const sending = online.length > 0

  async function copyKey() {
    try { await navigator.clipboard.writeText(st.device_key); setCopied(true); setTimeout(() => setCopied(false), 1500) } catch { /* ignore */ }
  }

  return (
    <>
      <section className={`card connect-hero ${sending ? 'is-on' : ''}`}>
        <span className="big-icon" aria-hidden="true">{sending ? '✅' : '📶'}</span>
        <div>
          <h2>{sending ? `ESP32 connected: ${online.map((d) => d.location).join(', ')}` : 'Waiting for the ESP32…'}</h2>
          <p className="muted">{sending
            ? 'Readings arrive every 3 seconds and are stored in the database with date and time.'
            : 'Follow the steps below. This page updates by itself every 2 seconds.'}</p>
        </div>
      </section>

      <section className="card">
        <h2>Option A · USB cable: laptop only, easiest (no Wi-Fi, no phone)</h2>
        <p className={st.usb?.status === 'connected' ? 'ok-line' : ''}>
          <b>USB status:</b> {st.usb?.status === 'connected' ? '✅ ' : '⏳ '}{st.usb?.message || 'starting…'}
          {st.usb?.readings > 0 && <> · {st.usb.readings} readings received</>}
        </p>
        <ol className="sub">
          <li>Upload the newest <code>farm_air_monitor.ino</code> to the ESP32 (close this black server window while uploading).</li>
          <li><b>Close the Arduino IDE Serial Monitor</b> (only one program can use the USB port).</li>
          <li>Keep the ESP32 plugged into this laptop and start <b>2_START_PROJECT.bat</b>. Within ~10 seconds the status above says <i>connected</i> and readings appear every 3 s.</li>
        </ol>
      </section>

      <section className="card">
        <h2>Option B · Wi-Fi (ESP32 away from the laptop)</h2>
        <ol className="steps">
          <Step n={1} done title="Dashboard server is running on this laptop">
            Laptop address: <code>http://{st.laptop_ip}:{st.port}</code>. Keep the black <b>2_START_PROJECT.bat</b> window open.
            First time only: double-click <b>8_ALLOW_FIREWALL.bat</b> and click <i>Yes</i>, so Windows lets the ESP32 in.
          </Step>
          <Step n={2} done={found} waiting={!found} title="Put the ESP32 on your Wi-Fi (from your phone, no code editing)">
            <ol className="sub">
              <li>Plug the ESP32 into USB. The yellow and red LEDs blink = setup mode.</li>
              <li>On your phone (or this laptop), connect to the Wi-Fi <b>FarmAir-Setup</b> (password <code>farmair123</code>). It says <b>"No internet"</b>: that is normal. Tap <b>"Stay connected"</b> and turn <b>mobile data OFF</b> for a minute.</li>
              <li>A setup page opens (or open <code>http://192.168.4.1</code>). Choose the <b>same Wi-Fi as this laptop</b>, type its password, area name and type.</li>
              {st.device_key && <li>Only if the page asks for a device key, use: <code>{st.device_key}</code>{' '}
                <button className="chip" type="button" onClick={copyKey}>{copied ? 'Copied ✓' : 'Copy'}</button>
                <span className="muted small"> (already built into the PRIVATE zip's sketch)</span></li>}
              <li>Press <b>Save and connect</b>. The ESP32 joins your Wi-Fi and finds this laptop by itself.</li>
            </ol>
            {st.discovery.length > 0 && <p className="ok-line">📡 ESP32 at <b>{st.discovery[0].ip}</b> found this laptop at {st.discovery[0].at.slice(11)}.</p>}
          </Step>
          <Step n={3} done={sending} waiting={found && !sending} title="ESP32 sends readings to the database">
            The green LED on the breadboard lights up and new rows appear in <b>Live monitor → Live raw data</b>.
          </Step>
        </ol>
      </section>

      <section className="card">
        <h2>Your sensor boxes</h2>
        {st.devices.length === 0 ? <p className="muted">No ESP32 has sent data yet.</p> : (
          <div className="table-wrap"><table>
            <thead><tr><th>Status</th><th>Area</th><th>Type</th><th>Device</th><th>Last reading</th><th>ESP32 test page</th></tr></thead>
            <tbody>{st.devices.map((d) => {
              const on = secondsAgo(d.last_seen, st.server_time) < 30
              return (
                <tr key={d.device_id}>
                  <td><span className={on ? 'dot-online' : 'dot-offline'} aria-hidden="true" /> {on ? 'online' : 'offline'}</td>
                  <td>{d.location}</td><td>{d.area_type}</td><td className="muted">{d.device_id}</td><td>{d.last_seen}</td>
                  <td>{d.last_ip && !['127.0.0.1', '::1'].includes(d.last_ip)
                    ? <a href={`http://${d.last_ip}/`} target="_blank" rel="noreferrer">http://{d.last_ip}/</a> : '—'}</td>
                </tr>
              )
            })}</tbody>
          </table></div>
        )}
      </section>

      <section className="card">
        <h2>Not connecting? Check these 5 things</h2>
        <ul className="schema">
          <li><b>Same Wi-Fi:</b> laptop and ESP32 on the same network. Phone hotspot: turn on <i>2.4 GHz / maximise compatibility</i>.</li>
          <li><b>Firewall:</b> run <b>8_ALLOW_FIREWALL.bat</b> once (click Yes).</li>
          <li><b>Wrong Wi-Fi password:</b> the ESP32 opens <b>FarmAir-Setup</b> again by itself. Just re-enter it.</li>
          <li><b>Change Wi-Fi later:</b> hold the ESP32's <b>BOOT</b> button for 3 seconds.</li>
          <li><b>Serial Monitor</b> (115200) in Arduino IDE prints exactly what the ESP32 is doing.</li>
        </ul>
      </section>
    </>
  )
}
