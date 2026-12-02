// Editorial safety guidance, not a catalog, diagnosis or availability source.
export const professionalGuidance: Readonly<
  Record<string, { title: string; advice: string; accent: string }>
> = {
  'ac-repair': {
    title: 'Persistent cooling, leaks or unusual noise',
    advice:
      'Arrange professional inspection when cooling or airflow changes persist, water leaks indoors, or unusual noises occur. Do not open electrical components or handle refrigerants. Ask whether installation or maintenance is included in the proposed scope; this guide does not confirm those services.',
    accent: '#6366f1',
  },
  'refrigerator-repair': {
    title: 'Temperature changes and door sealing concerns',
    advice:
      'Seek inspection for inconsistent cooling, repeated unusual sounds, water leakage or a damaged door seal. Avoid dismantling electrical or refrigerant systems. Follow the appliance manufacturer’s guidance for food storage when temperatures change.',
    accent: '#0f9d91',
  },
  'washing-machine-repair': {
    title: 'Drainage, inlet, spin and door problems',
    advice:
      'Stop using a machine that leaks, vibrates severely or has a damaged door or lid. Request inspection for water inlet, drainage or spin-cycle problems. Do not force a locked door or reach into moving parts.',
    accent: '#4f46e5',
  },
  'ro-repair': {
    title: 'Low flow, leaks and filter maintenance',
    advice:
      'Request professional inspection for persistent low water flow, leaks, unusual operation or filter replacement. Filter condition and replacement needs depend on the model and assessment. This service guide cannot establish drinking-water quality or safety.',
    accent: '#0f9d91',
  },
  electrical: {
    title: 'Damaged components, repeated trips or burning smells',
    advice:
      'Avoid touching exposed or damaged electrical components. Do not work on live wiring or open electrical panels. Seek qualified professional assistance for switch, socket, lighting, wiring or circuit-breaker faults. If there is immediate danger, keep away and contact the appropriate local emergency service.',
    accent: '#f5a623',
  },
  plumbing: {
    title: 'Recurring leaks, drainage and fitting problems',
    advice:
      'Arrange inspection for leaking taps or pipes, recurring drainage problems, flush or fitting faults and unexplained changes in water flow. Avoid contact with contaminated water. This service guide does not cover gas-line repairs or hazardous plumbing work.',
    accent: '#6366f1',
  },
};
