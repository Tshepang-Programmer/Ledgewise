// frontend/src/components/CategorySection.tsx
import { useId, useState } from "react";

import type { Category } from "../api";
import type { TreeRow } from "../categoryTree";
import AddCategoryForm from "./AddCategoryForm";
import CategoryRow, { type RowDnd } from "./CategoryRow";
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
  onEdit: (category: Category) => void;
  canReorder: boolean;
  onDropOn: (dragged: Category, target: Category) => Promise<void>;
  onArchive: (category: Category) => Promise<void>;
  onRestore: (category: Category) => Promise<void>;
  onDelete: (category: Category) => void;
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
  onEdit,
  canReorder,
  onDropOn,
  onArchive,
  onRestore,
  onDelete,
}: CategorySectionProps) {
  const headingId = useId();
  const panelId = useId();

  // Which add form is open in this section: the section's own ("top"), the one
  // under a particular parent (its id), or none.
  const [addingTo, setAddingTo] = useState<"top" | number | null>(null);

  const rowActions = { onEdit, onArchive, onRestore, onDelete };

  // Drag and drop. `dragged` is the category being dragged; `overId` is the row
  // it is currently hovering over. Only rows in the same sibling group are valid targets.
  const [dragged, setDragged] = useState<Category | null>(null);
  const [overId, setOverId] = useState<number | null>(null);

  function endDrag() {
    setDragged(null);
    setOverId(null);
  }

  function dndProps(siblings: Category[], index: number): { dnd?: RowDnd } {
    if (!canReorder) return {};
    const item = siblings[index];
    const valid = dragged !== null && dragged.id !== item.id && dragged.parent_id === item.parent_id;
    let dropPosition: RowDnd["dropPosition"] = null;
    if (valid && overId === item.id) {
      const from = siblings.findIndex((sibling) => sibling.id === dragged.id);
      dropPosition = from < index ? "after" : "before";
    }
    return {
      dnd: {
        isDragging: dragged?.id === item.id,
        dropPosition,
        onDragStart: (event, row) => {
          event.stopPropagation();
          event.dataTransfer.effectAllowed = "move";
          event.dataTransfer.setData("text/plain", String(item.id)); // Firefox needs data to start a drag
          if (row) event.dataTransfer.setDragImage(row, 16, 24);
          setDragged(item);
        },
        onDragEnd: endDrag,
        onDragOver: (event) => {
          if (!valid) return; // not preventing default = "can't drop here"
          event.preventDefault();
          event.stopPropagation();
          event.dataTransfer.dropEffect = "move";
          setOverId(item.id);
        },
        onDrop: (event) => {
          if (!valid || !dragged) return;
          event.preventDefault();
          event.stopPropagation();
          const source = dragged;
          endDrag();
          void onDropOn(source, item);
        },
      },
    };
  }
  const parents = rows.map((row) => row.parent);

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
            {rows.map(({ parent, children }, parentIndex) => {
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
                    {...dndProps(parents, parentIndex)}
                    {...rowActions}
                  />

                  {(showChildren || addingTo === parent.id) && (
                    <div className="cat-children">
                      {showChildren && (
                        <ul className="cat-list">
                          {children.map((child, childIndex) => (
                            <li key={child.id}>
                              <CategoryRow
                                category={child}
                                isChild
                                {...dndProps(children, childIndex)}
                                {...rowActions}
                              />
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
