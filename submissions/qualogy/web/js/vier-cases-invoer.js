// De invoer voor OpenFisca bij een voorbeeldcase: het toetsprofiel gaat direct in de uitkomsten.
export function caseInvoer(x) {
  const p = x.profiel;
  return { seal_niveau: x.seal, ...x.scope, beschikbaarheid: p.B, integriteit: p.I,
           vertrouwelijkheid: p.V, proceskritikaliteit: p.proceskritikaliteit };
}
