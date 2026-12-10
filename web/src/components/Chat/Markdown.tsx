/**
 * Markdown.tsx
 *
 * Renders assistant/user content as Markdown.
 *
 * Enabled: GFM (tables, task lists, strikethrough, autolinks), math via
 * KaTeX ($…$ and $$…$$), and syntax highlighting via highlight.js.
 *
 * Security: raw HTML is NOT enabled (no rehype-raw). Model output is
 * untrusted input, and allowing raw HTML through would be an XSS vector.
 * Images are supported through standard Markdown syntax, which keeps the
 * "images (future ready)" requirement satisfied without that risk.
 */

import { memo, useMemo, type ReactNode } from 'react'
import ReactMarkdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'
import remarkMath from 'remark-math'
import rehypeKatex from 'rehype-katex'
import rehypeHighlight from 'rehype-highlight'
import { useCopy } from '@/hooks/useCopy'
import { CheckIcon, CopyIcon } from '@/components/common/Icons'
import 'katex/dist/katex.min.css'

/** Recursively flatten a React subtree to plain text, for copying. */
function nodeToText(node: ReactNode): string {
  if (node === null || node === undefined || typeof node === 'boolean') return ''
  if (typeof node === 'string' || typeof node === 'number') return String(node)
  if (Array.isArray(node)) return node.map(nodeToText).join('')
  if (typeof node === 'object' && 'props' in (node as never)) {
    return nodeToText((node as { props: { children?: ReactNode } }).props.children)
  }
  return ''
}

/** Fenced code block with a language label and copy button. */
function CodeBlock({
  language,
  children,
}: {
  language: string
  children: ReactNode
}) {
  const { copied, copy } = useCopy()
  const source = useMemo(() => nodeToText(children), [children])

  return (
    <div className="code-block">
      <div className="code-block__header">
        <span className="code-block__lang">{language || 'text'}</span>
        <button
          className="code-block__copy"
          onClick={() => void copy(source)}
          aria-label={copied ? 'Code copied' : 'Copy code'}
          type="button"
        >
          {copied ? <CheckIcon size={12} /> : <CopyIcon size={12} />}
          {copied ? 'Copied' : 'Copy'}
        </button>
      </div>
      <pre>{children}</pre>
    </div>
  )
}

const components: Components = {
  /**
   * react-markdown v9 passes fenced blocks as <pre><code>. We intercept
   * at <pre> so the header/copy chrome wraps the whole block, and read
   * the language from the child <code> element's hljs class.
   */
  pre({ children }) {
    let language = ''

    const child = Array.isArray(children) ? children[0] : children
    if (
      child &&
      typeof child === 'object' &&
      'props' in (child as never)
    ) {
      const className =
        (child as { props?: { className?: string } }).props?.className ?? ''
      const match = /language-([\w-]+)/.exec(className)
      if (match?.[1]) language = match[1]
    }

    return <CodeBlock language={language}>{children}</CodeBlock>
  },

  /** Tables scroll horizontally instead of breaking the layout. */
  table({ children }) {
    return (
      <div className="table-wrapper">
        <table>{children}</table>
      </div>
    )
  },

  /** External links open safely in a new tab. */
  a({ href, children }) {
    return (
      <a href={href} target="_blank" rel="noopener noreferrer nofollow">
        {children}
      </a>
    )
  },

  /** Lazy-loaded images that degrade gracefully when the URL is dead. */
  img({ src, alt }) {
    return (
      <img
        src={typeof src === 'string' ? src : ''}
        alt={alt ?? ''}
        loading="lazy"
        onError={(event) => {
          event.currentTarget.style.display = 'none'
        }}
      />
    )
  },
}

const REMARK_PLUGINS = [remarkGfm, remarkMath]
const REHYPE_PLUGINS = [
  rehypeKatex,
  // ignoreMissing: an unknown language tag must not throw mid-render.
  //
  // Note: rehype-highlight pulls in lowlight's common grammar set
  // regardless of a `languages` override, so restricting the set here
  // does not shrink the bundle — measured, then reverted. The markdown
  // chunk is code-split away from the app shell instead
  // (see manualChunks in vite.config.ts).
  [rehypeHighlight, { ignoreMissing: true, detect: true }] as const,
]

/**
 * Memoised: during the typewriter reveal this re-renders on every
 * frame, and re-parsing unchanged markdown would be wasteful.
 */
export const Markdown = memo(function Markdown({ content }: { content: string }) {
  return (
    <div className="markdown">
      <ReactMarkdown
        remarkPlugins={REMARK_PLUGINS}
        /* eslint-disable-next-line @typescript-eslint/no-explicit-any */
        rehypePlugins={REHYPE_PLUGINS as any}
        components={components}
      >
        {content}
      </ReactMarkdown>
    </div>
  )
})
