import { useId, useState } from "react";

import type { Category } from "../api";
import type { TreeRow } from "../categoryTree";
import AddCategoryForm from "./AddCategoryForm";
import CategoryRow from "./CategoryRow";
import Icon from "./Icon";
import "./CategorySection.css";

type CategorySectionProps = {
  label: string;
  rows: TreeRow[];
  count: number;
  expanded: boolean;
  canAdd: boolean;
  emptyText: string;
  isParentExpanded: (id: number) => boolean;
  onSetParentExpanded: (id: number, open: boolean) => void;
  onToggle: () => void;
  onCreate: (name: string, parentId?: number) => Promise<void>;
  onRename: (id: number, name: string) => Promise<void>;
  onArchive: (category: Category) => Promise<void>;
  onRestore: (category: Category) => Promise<void>;
  onDelete: (category: Category) => Promise<void>;
};

export default function CategorySection({
  label,
  rows,
  count,
  expanded,
  canAdd,
  emptyText,
  isParentExpanded,
  onSetParentExpanded,
  onToggle,
  onCreate,
  onRename,
  onArchive,
  onRestore,
  onDelete,
}: CategorySectionProps) {
  const headingId = useId();
  const panelId = useId();

  // Which add form is open in this section: the section's own ("top"), the one
  // under a particular parent (its id), or none.
  const [addingTo, setAddingTo] = useState<"top" | number | null>(null);

  const rowActions = { onRename, onArchive, onRestore, onDelete };

  return (
    <section className="cat-section" aria-labelledby={headingId}>
      <h2 className="cat-section-heading" id={headingId}>
        <button
          className="cat-section-toggle"
          type="button"
          aria-expanded={expanded}
          aria-controls={panelId}
          onClick={onToggle}
        >
          <span className="cat-chevron" data-collapsed={!expanded}>
            <Icon name="chevronUp" />
          </span>
          <span>{label}</span>
          <span className="cat-section-count">{count}</span>
        </button>
      </h2>

      <div className="cat-section-body" id={panelId} hidden={!expanded}>
        {rows.length === 0 ? (
          <p className="cat-empty">{emptyText}</p>
        ) : (
          <ul className="cat-list">
            {rows.map(({ parent, children }) => {
              const open = isParentExpanded(parent.id);
              const showChildren = open && children.length > 0;
              return (
                <li key={parent.id} className="cat-node">
                  <CategoryRow
                    category={parent}
                    childCount={children.length}
                    childrenOpen={open}
                    onToggleChildren={() => onSetParentExpanded(parent.id, !open)}
                    onAddChild={() => {
                      onSetParentExpanded(parent.id, true);
                      setAddingTo(parent.id);
                    }}
                    {...rowActions}
                  />

                  {(showChildren || addingTo === parent.id) && (
                    <div className="cat-children">
                      {showChildren && (
                        <ul className="cat-list">
                          {children.map((child) => (
                            <li key={child.id}>
                              <CategoryRow category={child} isChild {...rowActions} />
                            </li>
                          ))}
                        </ul>
                      )}
                      {addingTo === parent.id && (
                        <AddCategoryForm
                          ariaLabel={`Name for the new subcategory of ${parent.name}`}
                          onSubmit={async (name) => {
                            await onCreate(name, parent.id);
                            setAddingTo(null);
                          }}
                          onCancel={() => setAddingTo(null)}
                        />
                      )}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}

        {canAdd &&
          (addingTo === "top" ? (
            <AddCategoryForm
              ariaLabel={`Name for the new ${label.toLowerCase()} category`}
              onSubmit={async (name) => {
                await onCreate(name);
                setAddingTo(null);
              }}
              onCancel={() => setAddingTo(null)}
            />
          ) : (
            <button className="cat-add-button" type="button" onClick={() => setAddingTo("top")}>
              + Add category
            </button>
          ))}
      </div>
    </section>
  );
}