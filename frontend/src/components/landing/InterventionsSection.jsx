import Reveal from '../common/Reveal'
import { actionIcon } from '../common/actionIcons'
import { INTERVENTION_TRIGGERS, INTERVENTION_TYPES } from '../../data/methodology'

export default function InterventionsSection() {
  return (
    <section className="border-t border-line bg-plaster">
      <div className="mx-auto max-w-[1440px] px-4 py-20 sm:px-6 lg:px-10 lg:py-28">
        <div className="grid gap-12 lg:grid-cols-[0.8fr_1.2fr] lg:gap-20">
          <Reveal className="lg:sticky lg:top-28 lg:self-start">
            <p className="kicker">Cooling actions</p>
            <h2 className="display-lg mt-4 max-w-[12ch] text-balance">Eight actions, each with a trigger.</h2>
            <p className="lede mt-6">
              An action is only proposed for a zone when that zone's own measurements cross its
              trigger. Costs, guaranteed temperature reductions and land availability are not
              estimated, and the product never shows them.
            </p>
          </Reveal>
          <ol className="divide-y divide-line border-y border-line">
            {INTERVENTION_TRIGGERS.map((item, index) => {
              const Icon = actionIcon(item.id)
              const type = INTERVENTION_TYPES[item.id]
              return (
                <Reveal as="li" key={item.id} delay={index * 0.03} amount={0.6}>
                  <div className="grid grid-cols-[auto_1fr] gap-x-5 gap-y-2 py-6 sm:grid-cols-[auto_1fr_auto] sm:items-start">
                    <span className="grid h-11 w-11 place-items-center rounded-full border border-line bg-paper text-ink">
                      <Icon size={19} strokeWidth={1.6} />
                    </span>
                    <div>
                      <h3 className="text-lg font-semibold" style={{ fontStretch: '106%' }}>
                        {type?.label}
                      </h3>
                      <p className="mt-1 text-[15px] leading-relaxed text-ink-3">{type?.summary}</p>
                    </div>
                    <p className="num col-start-2 text-[13px] text-ink-2 sm:col-start-3 sm:max-w-[16rem] sm:pt-1 sm:text-right">
                      {item.trigger}
                    </p>
                  </div>
                </Reveal>
              )
            })}
          </ol>
        </div>
      </div>
    </section>
  )
}
