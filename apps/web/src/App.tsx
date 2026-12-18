import {
  checksums,
  features,
  installSteps,
  limitations,
  privacyPoints,
  requirements,
  site,
} from "./content";

function feedbackHref(): string {
  const subject = encodeURIComponent(site.feedbackSubject);
  return `mailto:${site.feedbackEmail}?subject=${subject}`;
}

export function App() {
  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>

      <header className="hero" id="top">
        <div className="hero-plane" aria-hidden="true">
          <div className="hero-grid" />
          <div className="product-stage">
            <div className="stage-chrome">
              <span />
              <span />
              <span />
              <em>ClipForge AI — local host</em>
            </div>
            <div className="stage-body">
              <aside className="stage-lib">
                <strong>Library</strong>
                <i />
                <i />
                <i />
              </aside>
              <div className="stage-main">
                <div className="stage-monitor">
                  <span>Approximate preview</span>
                </div>
                <div className="stage-timeline">
                  <b style={{ width: "28%" }} />
                  <b style={{ width: "18%" }} />
                  <b style={{ width: "34%" }} />
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="hero-copy">
          <p className="brand">{site.brand}</p>
          <h1>{site.headline}</h1>
          <p className="lede">{site.support}</p>
          <div className="cta-row">
            <span className="cta cta-disabled" aria-disabled="true">
              Private alpha — not publicly downloadable yet
            </span>
            <a className="cta cta-secondary" href="#install">
              Setup overview
            </a>
          </div>
          <p className="hero-note">Illustration of the desktop layout — not a live demo in the browser.</p>
        </div>
      </header>

      <main id="main">
        <section className="section" id="product">
          <h2>What it does</h2>
          <p className="section-lede">
            One local workflow from long recording to a keep-list you can revise and export.
          </p>
          <ol className="steps">
            <li>Import a local video (source stays read-only)</li>
            <li>Run analysis and generate a draft edit list</li>
            <li>Split, trim, remove, restore, reorder — undo/redo via revisions</li>
            <li>Export watermark-free 1080p to a folder you choose</li>
          </ol>
          <ul className="feature-list">
            {features.map((f) => (
              <li key={f}>{f}</li>
            ))}
          </ul>
        </section>

        <section className="section" id="requirements">
          <h2>Requirements</h2>
          <p className="section-lede">Honest prerequisites for the current private alpha.</p>
          <ul className="plain-list">
            {requirements.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </section>

        <section className="section" id="install">
          <h2>Install</h2>
          <p className="section-lede">
            There is no public installer yet. Developer and private-alpha setup looks like this:
          </p>
          <ol className="plain-list numbered">
            {installSteps.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ol>
        </section>

        <section className="section" id="privacy">
          <h2>Privacy</h2>
          <p className="section-lede">The website is marketing only. Editing happens on your PC.</p>
          <ul className="plain-list">
            {privacyPoints.map((p) => (
              <li key={p}>{p}</li>
            ))}
          </ul>
        </section>

        <section className="section" id="limitations">
          <h2>Known limitations</h2>
          <p className="section-lede">We do not claim unmeasured speed, quality, or user counts.</p>
          <dl className="limit-list">
            {limitations.map((row) => (
              <div key={row.area}>
                <dt>{row.area}</dt>
                <dd>{row.detail}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section className="section" id="download">
          <h2>Download &amp; checksums</h2>
          <p className="section-lede">
            No Windows artifact is published for public download. Checksums will appear here when a
            reviewed build ships.
          </p>
          <div className="table-wrap" role="region" aria-label="Checksum table">
            <table>
              <thead>
                <tr>
                  <th scope="col">File</th>
                  <th scope="col">Version</th>
                  <th scope="col">SHA-256</th>
                </tr>
              </thead>
              <tbody>
                {checksums.map((row) => (
                  <tr key={row.file}>
                    <td>{row.file}</td>
                    <td>{row.version}</td>
                    <td>
                      <code>{row.sha256}</code>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="section" id="feedback">
          <h2>Feedback</h2>
          <p className="section-lede">
            Transparent email only — no account, no upload form, no waitlist counter.
          </p>
          <a className="cta cta-secondary" href={feedbackHref()}>
            Email feedback
          </a>
          <p className="fineprint">
            Opens your mail client to <code>{site.feedbackEmail}</code> (placeholder inbox until a
            real address is configured).
          </p>
        </section>
      </main>

      <footer className="site-footer">
        <p>
          <strong>{site.brand}</strong> · {site.versionLabel}
        </p>
        <p>
          <a href="#top">Back to top</a>
          {" · "}
          <a href="#limitations">Limitations</a>
          {" · "}
          <a href={feedbackHref()}>Feedback</a>
        </p>
        <p className="fineprint">
          This site does not process video. Free local editing does not require an account.
        </p>
      </footer>
    </>
  );
}
