# Ce qui change ici

Copie de `vello_encoding` 0.9.0 (crates.io, Apache-2.0 ou MIT, les auteurs de Vello). Un seul endroit diffère, marqué « NEMO » dans `src/config.rs` et exporté par `src/lib.rs` : la place que Vello réserve sur la carte n'est plus fixe. `../src/charge.rs` l'estime et la règle avant chaque dessin. Sans cela, une image très chargée ou très grande sort noire, sans message.
