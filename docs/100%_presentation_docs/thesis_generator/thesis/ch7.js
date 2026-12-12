// References: numbered by order of first citation (b.citeOrder holds the original ids in that order).
const REFS = {
  1: "K. Wiegers and J. Beatty, //Software Requirements//, 3rd ed. Redmond, WA, USA: Microsoft Press, 2013.",
  2: "R. S. Pressman and B. R. Maxim, //Software Engineering: A Practitioner’s Approach//, 9th ed. New York, NY, USA: McGraw-Hill, 2020.",
  3: "I. Sommerville, //Software Engineering//, 10th ed. Harlow, U.K.: Pearson, 2016.",
  4: "P. Lewis //et al.//, “Retrieval-augmented generation for knowledge-intensive NLP tasks,” in //Proc. Adv. Neural Inf. Process. Syst. (NeurIPS)//, vol. 33, 2020, pp. 9459–9474.",
  5: "R. T. Fielding, “Architectural styles and the design of network-based software architectures,” Ph.D. dissertation, Dept. Inf. Comput. Sci., Univ. California, Irvine, CA, USA, 2000.",
  6: "P. Lops, M. de Gemmis, and G. Semeraro, “Content-based recommender systems: State of the art and trends,” in //Recommender Systems Handbook//, F. Ricci, L. Rokach, B. Shapira, and P. B. Kantor, Eds. Boston, MA, USA: Springer, 2011, pp. 73–105.",
  7: "F. Ricci, L. Rokach, and B. Shapira, Eds., //Recommender Systems Handbook//, 2nd ed. New York, NY, USA: Springer, 2015.",
  8: "K. Schwaber and J. Sutherland, “The Scrum Guide,” Nov. 2020. [Online]. Available: https://scrumguides.org. Accessed: Dec. 5, 2026.",
  9: "E. Gamma, R. Helm, R. Johnson, and J. Vlissides, //Design Patterns: Elements of Reusable Object-Oriented Software//. Reading, MA, USA: Addison-Wesley, 1994.",
  10: "C. Larman, //Applying UML and Patterns: An Introduction to Object-Oriented Analysis and Design and Iterative Development//, 3rd ed. Upper Saddle River, NJ, USA: Prentice Hall, 2004.",
  11: "//Systems and Software Engineering: Life Cycle Processes: Requirements Engineering//, ISO/IEC/IEEE Standard 29148:2018, 2018.",
  12: "M. Jones, J. Bradley, and N. Sakimura, “JSON Web Token (JWT),” Internet Eng. Task Force, RFC 7519, May 2015.",
  13: "N. Provos and D. Mazières, “A future-adaptable password scheme,” in //Proc. USENIX Annu. Tech. Conf., FREENIX Track//, Monterey, CA, USA, 1999, pp. 81–91.",
  14: "S. Ramírez, “FastAPI documentation.” [Online]. Available: https://fastapi.tiangolo.com. Accessed: Dec. 5, 2026.",
  15: "PostgreSQL Global Development Group, “PostgreSQL documentation.” [Online]. Available: https://www.postgresql.org/docs. Accessed: Dec. 5, 2026.",
  16: "Google, “Flutter documentation.” [Online]. Available: https://docs.flutter.dev. Accessed: Dec. 5, 2026.",
  17: "Google, “Firebase Cloud Messaging.” [Online]. Available: https://firebase.google.com/docs/cloud-messaging. Accessed: Dec. 5, 2026.",
  18: "MapLibre contributors, “MapLibre GL.” [Online]. Available: https://maplibre.org. Accessed: Dec. 5, 2026.",
  19: "OpenStreetMap contributors, “OpenStreetMap, Photon and Nominatim.” [Online]. Available: https://www.openstreetmap.org. Accessed: Dec. 5, 2026.",
  20: "HeiGIT, “openrouteservice API documentation.” [Online]. Available: https://openrouteservice.org/dev. Accessed: Dec. 5, 2026.",
  21: "Anthropic, “Claude API documentation.” [Online]. Available: https://docs.anthropic.com. Accessed: Dec. 5, 2026.",
  22: "Google, “Google Maps Platform documentation.” [Online]. Available: https://developers.google.com/maps/documentation. Accessed: Dec. 5, 2026.",
  23: "Google, “Google Identity: Sign in with Google.” [Online]. Available: https://developers.google.com/identity. Accessed: Dec. 5, 2026.",
  24: "J. Klensin, “Simple Mail Transfer Protocol,” Internet Eng. Task Force, RFC 5321, Oct. 2008.",
};
module.exports = (b) => {
  b.chapter("References");
  b.p("The sources cited in this thesis are listed below in the order in which they are first cited, in IEEE format.");
  const { Paragraph, TextRun, AlignmentType, TabStopType } = require("./lib").D;
  const { FONT } = require("./lib");
  const missing = [];
  b.citeOrder.forEach((old, i) => {
    if (!REFS[old]) { missing.push(old); return; }
    b.add(new Paragraph({
      alignment: AlignmentType.LEFT,
      indent: { left: 567, hanging: 567 },
      tabStops: [{ type: TabStopType.LEFT, position: 567 }],
      spacing: { line: 276, after: 100 },
      children: [new TextRun({ text: `[${i + 1}]\t`, font: FONT }), ...b.runs(REFS[old])],
    }));
  });
  if (missing.length) console.error("UNKNOWN CITATIONS:", missing);
  const unused = Object.keys(REFS).map(Number).filter(n => !b.citeOrder.includes(n));
  if (unused.length) console.error("UNCITED REFERENCES (dropped):", unused);
};
