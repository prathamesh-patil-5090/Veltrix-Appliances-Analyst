export const ANALYST_NAME = 'V-Analyst'

export function AnalystAvatar() {
  return (
    <img
      src="/analyst.svg"
      width={32}
      height={32}
      alt=""
      className="h-8 w-8 shrink-0 rounded-full"
      draggable={false}
    />
  )
}
